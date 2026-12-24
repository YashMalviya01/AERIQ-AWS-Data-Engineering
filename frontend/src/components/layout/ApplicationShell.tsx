import { useElementSize } from '../../hooks/useElementSize';
import { useSnapshotClock } from '../../lib/snapshotClock';
import { SnapshotQueryStatus } from '../ui/SnapshotQueryStatus';
import { useCallback, useEffect, useRef, useState, type CSSProperties } from 'react';
import { LockKeyhole, Menu, X } from 'lucide-react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { useLocation } from 'react-router-dom';
import { apiClient, ApiClientError } from '../../api/client';
import {
  useApiHealth,
  useDashboardSnapshot,
  useLatestPipelineExecution,
} from '../../api/queries';
import { PAGE_ROUTES } from '../../config/routes';
import { formatSnapshotTimestamp, getSnapshotFreshness, getSnapshotAge } from '../../lib/snapshotFormat';
import { useAuth } from '../../auth/AuthProvider';
import { queryClient } from '../../api/queryClient';
import { apiQueryKeys } from '../../api/queries';
import { parsePipelineExecution } from '../../api/snapshot';
import type { DashboardSnapshot, PipelineExecution } from '../../types/api';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { ErrorState } from '../ui/ErrorState';
import { StatusIndicator } from '../ui/StatusIndicator';
import { Modal } from '../ui/Modal';
import { ProgressBar } from '../analytics/ProgressBar';
import { RunwayNavigation } from './RunwayNavigation';

interface ApplicationShellProps {
  children: React.ReactNode;
}

export function ApplicationShell({ children }: ApplicationShellProps) {
  const location = useLocation();
  const headerSize = useElementSize<HTMLElement>();
  const reducedMotion = Boolean(useReducedMotion());
  const health = useApiHealth();
  const snapshot = useDashboardSnapshot();
  const pipeline = useLatestPipelineExecution();
  const auth = useAuth();
  const [isNavigationOpen, setIsNavigationOpen] = useState(false);
  const [isUpdateModalOpen, setIsUpdateModalOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [execution, setExecution] = useState<PipelineExecution | null>(null);
  const [pipelineError, setPipelineError] = useState<string | null>(null);
  const [snapshotNotice, setSnapshotNotice] = useState<string | null>(null);
  const [elapsedNow, setElapsedNow] = useState(() => Date.now());
  const submissionLockRef = useRef(false);
  const monitorDeadlineRef = useRef<{ id: string | null; deadline: number } | null>(null);
  const previousPathRef = useRef(location.pathname);
  const headingRouteRef = useRef(location.pathname);
  useEffect(() => {
    if (headingRouteRef.current === location.pathname) return;
    headingRouteRef.current = location.pathname;
    window.scrollTo({ top: 0, left: 0, behavior: 'instant' });
  }, [location.pathname]);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const currentPage = PAGE_ROUTES.find(
    (page) => page.path === location.pathname,
  );
  const previousIndex = PAGE_ROUTES.findIndex(
    (page) => page.path === previousPathRef.current,
  );
  const currentIndex = PAGE_ROUTES.findIndex(
    (page) => page.path === location.pathname,
  );
  const pageDirection = currentIndex >= previousIndex ? 1 : -1;
  const apiStatus = health.isPending
    ? 'CHECKING'
    : health.data
      ? 'CONNECTED'
      : health.error instanceof ApiClientError &&
          health.error.kind === 'configuration'
        ? 'CONFIGURATION ERROR'
        : 'UNAVAILABLE';
  const apiTone = health.data ? 'success' : health.isPending ? 'info' : 'error';
  const snapshotNow = useSnapshotClock();
  const snapshotFreshness = getSnapshotFreshness(
    snapshot.data?.generated_at ?? null, snapshotNow,
  );
  const pipelineStatus = pipeline.data?.status ?? (
    pipeline.isPending ? 'CHECKING' : 'UNAVAILABLE'
  );
  const pipelineTone =
    pipeline.data?.status === 'SUCCEEDED'
      ? 'success'
      : pipeline.data?.status === 'RUNNING'
        ? 'accent'
        : pipeline.data?.status === 'FAILED' ||
            pipeline.data?.status === 'TIMED_OUT' ||
            pipeline.data?.status === 'ABORTED'
          ? 'error'
          : pipeline.isPending
            ? 'neutral'
            : 'warning';
  const pipelineActive =
    ['RUNNING', 'PENDING_REDRIVE'].includes(pipeline.data?.status ?? '') ||
    Boolean(
      execution &&
        ['RUNNING', 'PENDING_REDRIVE'].includes(execution.status),
    );

  const retrySnapshot = () => {
    void snapshot.refetch();
  };

  if (previousPathRef.current !== location.pathname) {
    previousPathRef.current = location.pathname;
  }

  const closeNavigation = useCallback(() => {
    setIsNavigationOpen(false);
    menuButtonRef.current?.focus();
  }, []);

  useEffect(() => {
    if (!isNavigationOpen) return;

    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') closeNavigation();
    };
    window.addEventListener('keydown', handleEscape);
    return () => window.removeEventListener('keydown', handleEscape);
  }, [closeNavigation, isNavigationOpen]);

  useEffect(() => {
    if (!execution || !auth.isAdministrator ||
        !['RUNNING', 'PENDING_REDRIVE'].includes(execution.status)) return;
    const interval = window.setInterval(() => setElapsedNow(Date.now()), 1000);
    return () => window.clearInterval(interval);
  }, [auth.isAdministrator, execution]);

  useEffect(() => {
    if (!execution ||
        !auth.isAdministrator ||
        !auth.accessToken ||
        ['SUCCEEDED', 'FAILED', 'TIMED_OUT', 'ABORTED'].includes(execution.status)) {
      return;
    }

    let stopped = false;
    let invalidated = false;
    let inFlight = false;
    const controller = new AbortController();
    const stop = () => {
      stopped = true;
      controller.abort();
      window.clearInterval(interval);
      window.clearTimeout(watchdog);
    };
    if (monitorDeadlineRef.current?.id !== execution.execution_id) {
      monitorDeadlineRef.current = { id: execution.execution_id, deadline: Date.now() + 30 * 60 * 1000 };
    }
    const deadline = monitorDeadlineRef.current.deadline;

    const stopForAuthorization = (error: ApiClientError) => {
      stop();
      if (error.status === 401) {
        auth.clearSession();
        setPipelineError('Your session expired. Sign in again to continue.');
      } else if (error.status === 403) {
        setPipelineError('Administrator authorization was revoked.');
      }
    };

    const poll = async () => {
      if (stopped || inFlight) return;
      if (Date.now() >= deadline) {
        stop();
        setPipelineError('Pipeline status monitoring timed out. The execution may still be active.');
        return;
      }
      inFlight = true;
      try {
        const next = parsePipelineExecution(
          await apiClient.get<unknown>(
            `/api/v1/pipeline/status/${encodeURIComponent(execution.execution_id ?? '')}`,
            { authenticated: true, signal: controller.signal },
          ),
        );
        if (stopped) return;
        setExecution(next);

        if (next.status === 'SUCCEEDED' && !invalidated) {
          invalidated = true;
          stop();
          await queryClient.invalidateQueries({ queryKey: apiQueryKeys.dashboard() });
          await queryClient.invalidateQueries({ queryKey: apiQueryKeys.pipeline() });
          const refreshedId = queryClient.getQueryData<DashboardSnapshot>(apiQueryKeys.dashboard())?.execution_id ?? null;
          setSnapshotNotice(
            refreshedId !== next.execution_id
              ? 'The pipeline succeeded, but the displayed snapshot does not match that execution. Publication is not confirmed.'
              : 'The pipeline succeeded. Shared dashboard and pipeline data have been refreshed.',
          );
        } else if (['FAILED', 'TIMED_OUT', 'ABORTED'].includes(next.status)) {
          stop();
          setPipelineError(`Pipeline ended with status ${next.status}.`);
        }
      } catch (error) {
        if (stopped) return;
        if (error instanceof ApiClientError &&
            (error.status === 401 || error.status === 403)) {
          stopForAuthorization(error);
        } else if (error instanceof ApiClientError) {
          setPipelineError(error.code === 'NETWORK_ERROR'
            ? 'Network failure while checking status. Monitoring will continue for the timeout window.'
            : error.message);
        }
      } finally {
        inFlight = false;
      }
    };

    const watchdog = window.setTimeout(() => {
      if (stopped) return;
      stop();
      setPipelineError('Pipeline status monitoring timed out. The execution may still be active.');
    }, Math.max(0, deadline - Date.now()));
    const interval = window.setInterval(() => void poll(), 15_000);
    void poll();
    return stop;
  }, [
    auth.accessToken,
    auth.clearSession,
    auth.isAdministrator,
    execution?.execution_id,
    execution?.status,
  ]);

  useEffect(() => {
    if (!auth.isAdministrator) {
      setExecution(null);
      setPipelineError(null);
      setIsUpdateModalOpen(false);
    }
  }, [auth.isAdministrator]);

  const startPipeline = async () => {
    if (!auth.isAdministrator ||
        submissionLockRef.current ||
        isSubmitting ||
        pipelineActive) {
      return;
    }
    submissionLockRef.current = true;
    setIsSubmitting(true);
    setPipelineError(null);
    setSnapshotNotice(null);
    try {
      const accepted = parsePipelineExecution(
        await apiClient.post<unknown>(
          '/api/v1/pipeline/run',
          {},
          { authenticated: true },
        ),
      );
      setExecution(accepted);
      setIsUpdateModalOpen(false);
    } catch (error) {
      if (error instanceof ApiClientError) {
        if (error.status === 401) {
          auth.clearSession();
          setPipelineError('Your session expired. Sign in again to continue.');
        } else if (error.status === 403) {
          setPipelineError('Administrator authorization was denied.');
        } else if (error.status === 409 && error.code === 'PIPELINE_BUSY') {
          setPipelineError('The pipeline is already busy. No new execution was started.');
        } else if (error.kind === 'network') {
          setPipelineError('Network failure: the execution was not confirmed. Check status before retrying.');
        } else {
          setPipelineError(error.message);
        }
      } else {
        setPipelineError('The pipeline request failed.');
      }
    } finally {
      submissionLockRef.current = false;
      setIsSubmitting(false);
    }
  };

  return (
    <div
      className="app-shell"
      style={{ '--app-header-height': `${headerSize.height}px` } as CSSProperties}
      data-page-accent={currentPage?.accent ?? 'global-overview'}
    >
      <RunwayNavigation
        isOpen={isNavigationOpen}
        onClose={closeNavigation}
      />

      {isNavigationOpen && (
        <button
          aria-label="Close navigation"
          className="app-sidebar-backdrop"
          onClick={closeNavigation}
          type="button"
        />
      )}

      <div className="app-main">
        <header className="app-header" ref={headerSize.ref}>
          <button
            aria-controls="aeriq-navigation"
            aria-expanded={isNavigationOpen}
            aria-label={isNavigationOpen ? 'Close navigation menu' : 'Open navigation menu'}
            className="app-header__menu"
            onClick={() => setIsNavigationOpen((open) => !open)}
            ref={menuButtonRef}
            type="button"
          >
            {isNavigationOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
          <div className="app-header__brand" aria-label="AERIQ aviation intelligence">
            <span>AERIQ</span>
            <span>AVIATION INTELLIGENCE</span>
          </div>
          <div className="app-header__signals">
            <div className="app-header__status-group">
              <div className="app-header__signal">
                <span>API CONNECTIVITY</span>
                <StatusIndicator label={apiStatus} status={apiTone} />
              </div>
              <div className="app-header__signal">
                <span>SNAPSHOT FRESHNESS</span>
                <strong>{snapshotFreshness}</strong>
                <small>
                  Generated {formatSnapshotTimestamp(snapshot.data?.generated_at ?? null)}
                </small>
                <small>Age: {getSnapshotAge(snapshot.data?.generated_at ?? null, snapshotNow)}</small>
                {snapshot.isRefetchError && (
                  <Badge tone="warning">STALE DATA</Badge>
                )}
              </div>
              <div className="app-header__signal">
                <span>LATEST PIPELINE EXECUTION</span>
                <Badge tone={pipelineTone}>{pipelineStatus}</Badge>
              </div>
            </div>
            <div className="app-header__action-group">
              <span className="app-header__viewer">
                {!auth.isConfigured
                  ? 'PUBLIC VIEWER'
                  : auth.isLoading
                    ? 'CHECKING SESSION'
                    : auth.user
                      ? auth.isAdministrator
                        ? 'AUTHENTICATED ADMINISTRATOR'
                        : 'AUTHENTICATED VIEWER'
                      : 'PUBLIC VIEWER'}
              </span>
              <Button
                aria-label="Refresh dashboard snapshot"
                className="app-header__refresh"
                disabled={snapshot.isFetching}
                onClick={retrySnapshot}
                size="small"
                variant="ghost"
              >
                REFRESH
              </Button>
              {auth.isConfigured && auth.user ? (
                <Button
                  aria-label="Sign out of administrator session"
                  className="app-header__sign-in"
                  onClick={() => void auth.signOut()}
                  size="small"
                  variant="ghost"
                >
                  <LockKeyhole aria-hidden="true" size={15} />
                  <span>SIGN OUT</span>
                </Button>
              ) : auth.isConfigured ? (
                <Button
                  aria-label="Administrator sign-in"
                  className="app-header__sign-in"
                  onClick={() => void auth.signIn()}
                  size="small"
                  variant="ghost"
                >
                  <LockKeyhole aria-hidden="true" size={15} />
                  <span>ADMIN SIGN-IN</span>
                </Button>
              ) : (
                <button
                  aria-label="Administrator sign-in not configured"
                  className="app-header__sign-in"
                  disabled
                  title="Configure VITE_COGNITO_CLIENT_ID and Cognito settings"
                  type="button"
                >
                  <LockKeyhole aria-hidden="true" size={15} />
                  <span>ADMIN SIGN-IN</span>
                </button>
              )}
              {auth.isAdministrator && (
                <Button
                  aria-label="Update data"
                  className="app-header__update"
                  disabled={isSubmitting || pipelineActive}
                  onClick={() => setIsUpdateModalOpen(true)}
                  size="small"
                >
                  UPDATE DATA
                </Button>
              )}
            </div>
          </div>
        </header>

        <Modal
          isOpen={isUpdateModalOpen}
          onClose={() => {
            if (!isSubmitting) setIsUpdateModalOpen(false);
          }}
          title="Confirm data update"
        >
          <p>Start a new AERIQ ingestion and processing execution?</p>
          {pipelineError && <ErrorState title="Pipeline request failed" description={pipelineError} />}
          <div className="pipeline-modal__actions">
            <Button
              disabled={isSubmitting}
              onClick={() => setIsUpdateModalOpen(false)}
              variant="secondary"
            >
              CANCEL
            </Button>
            <Button
              disabled={isSubmitting || pipelineActive}
              onClick={() => void startPipeline()}
              variant="primary"
            >
              {isSubmitting ? 'STARTING...' : 'CONFIRM UPDATE'}
            </Button>
          </div>
        </Modal>

        <div className="app-content">
          {auth.error && <ErrorState title="Authentication unavailable" description={auth.error} />}
          {auth.isAdministrator && execution && (
            <section className="pipeline-monitor" aria-label="Pipeline execution status">
              <div className="pipeline-monitor__heading">
                <StatusIndicator
                  label={execution.status}
                  status={
                    execution.status === 'SUCCEEDED'
                      ? 'success'
                      : ['FAILED', 'TIMED_OUT', 'ABORTED'].includes(execution.status)
                        ? 'error'
                        : execution.status === 'RUNNING'
                          ? 'accent'
                          : 'neutral'
                  }
                />
                <strong>{execution.execution_id}</strong>
              </div>
              {execution.status === 'RUNNING' && (
                <ProgressBar
                  label="Monitoring timeout"
                  max={30 * 60}
                  value={
                    execution.started_at
                      ? Math.min(
                          30 * 60,
                          Math.max(
                            0,
                            Math.floor((elapsedNow - Date.parse(execution.started_at)) / 1000),
                          ),
                        )
                      : 0
                  }
                  valueText="30 minute maximum"
                  tone="accent"
                />
              )}
              <div className="pipeline-monitor__times">
                <span>Started: {execution.started_at ?? 'Not reported'}</span>
                <span>Completed: {execution.completed_at ?? 'Not reported'}</span>
                <span>
                  Elapsed:{' '}
                  {execution.duration_seconds !== null &&
                   execution.duration_seconds !== undefined
                    ? `${execution.duration_seconds} seconds`
                    : execution.started_at
                      ? `${Math.max(0, Math.floor((elapsedNow - Date.parse(execution.started_at)) / 1000))} seconds`
                      : 'Not reported'}
                </span>
              </div>
            </section>
          )}
          {pipelineError && (
            <ErrorState title="Pipeline unavailable" description={pipelineError} />
          )}
          {snapshotNotice && (
            <StatusIndicator label={snapshotNotice} status="warning" />
          )}
          <SnapshotQueryStatus query={snapshot} />
          <AnimatePresence initial={false} mode="wait">
            <motion.div
              animate={{ opacity: 1, y: 0 }}
              initial={
                reducedMotion
                  ? false
                  : { opacity: 0, y: pageDirection > 0 ? 8 : -8 }
              }
              key={location.pathname}
              transition={{ duration: 0.16, ease: 'easeOut' }}
            >
              {children}
            </motion.div>
          </AnimatePresence>
          {snapshot.data && (
            <footer className="snapshot-attribution" aria-label="Published data attribution">
              {snapshot.data.data.documentation.availability?.positions !== 'unavailable_public_permission_unconfirmed_or_prohibited' && (
                <span>Contains information from <a href="https://www.adsb.lol/docs/open-data/api">ADSB.lol</a>, available under the <a href="https://opendatacommons.org/licenses/odbl/1-0/">Open Database License (ODbL 1.0)</a>.</span>
              )}
              <span>Airport reference data: <a href="https://ourairports.com/data/">OurAirports · Public Domain</a>.</span>
              <span><a href="https://airlabs.co/">AirLabs</a> snapshot use is owner-confirmed; provider-specific terms remain applicable.</span>
            </footer>
          )}
        </div>
      </div>
    </div>
  );
}
