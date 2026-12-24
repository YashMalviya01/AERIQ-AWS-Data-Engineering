import { LayoutDashboard, Plane, Search, X } from 'lucide-react';
import { useReducedMotion } from 'motion/react';
import { useState } from 'react';
import {
  CartesianGrid,
  Line,
  LineChart,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ChartCard } from '../components/charts/ChartCard';
import { ChartLegend } from '../components/charts/ChartLegend';
import { ChartTooltip } from '../components/charts/ChartTooltip';
import { ResponsiveChart } from '../components/charts/ResponsiveChart';
import { Gauge } from '../components/analytics/Gauge';
import { KPICard } from '../components/analytics/KPICard';
import { ProgressBar } from '../components/analytics/ProgressBar';
import { StaggeredGrid, StaggerItem } from '../components/motion/AnimationPrimitives';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { DataTable, type DataTableColumn } from '../components/ui/DataTable';
import { DataUnavailable } from '../components/ui/DataUnavailable';
import { EmptyState } from '../components/ui/EmptyState';
import { ErrorState } from '../components/ui/ErrorState';
import { IconButton } from '../components/ui/IconButton';
import { LoadingState } from '../components/ui/LoadingState';
import { Modal } from '../components/ui/Modal';
import { PageHeader } from '../components/ui/PageHeader';
import { SearchInput } from '../components/ui/SearchInput';
import { SectionHeader } from '../components/ui/SectionHeader';
import { Select } from '../components/ui/Select';
import { Skeleton } from '../components/ui/Skeleton';
import { StatusIndicator } from '../components/ui/StatusIndicator';
import { Tabs, type TabItem } from '../components/ui/Tabs';
import { Tooltip } from '../components/ui/Tooltip';
import { PAGE_ROUTES } from '../config/routes';
import {
  chartAccentOutlineProps,
  chartAxisProps,
  chartGridProps,
  chartPageAccentProps,
  chartTooltipProps,
} from '../charts/theme';
import { getChartAnimation } from '../charts/animations';
import { formatAxisTick } from '../charts/format';

interface ShowcaseRow {
  id: string;
  sample: string;
  value: number;
}

const sampleRows: ShowcaseRow[] = [
  { id: 'sample-a', sample: 'Synthetic sample A', value: 128 },
  { id: 'sample-b', sample: 'Synthetic sample B', value: 246 },
];

const sampleChartData = [
  { sample: 'A', value: 12 },
  { sample: 'B', value: 19 },
  { sample: 'C', value: 15 },
  { sample: 'D', value: 24 },
  { sample: 'E', value: 21 },
];

const sampleColumns: DataTableColumn<ShowcaseRow>[] = [
  { key: 'sample', header: 'Sample', render: (row) => row.sample },
  {
    key: 'value',
    header: 'Illustrative value',
    render: (row) => row.value.toLocaleString(),
    align: 'end',
  },
];

const showcaseTabs: TabItem[] = [
  { value: 'overview', label: 'Overview', content: 'Synthetic overview panel.' },
  { value: 'details', label: 'Details', content: 'Synthetic detail panel.' },
  { value: 'disabled', label: 'Disabled', content: 'Unavailable tab.', disabled: true },
];

const options = [
  { value: 'day', label: 'Last day' },
  { value: 'week', label: 'Last week' },
];

export function ComponentShowcase() {
  const [activeTab, setActiveTab] = useState('overview');
  const [modalOpen, setModalOpen] = useState(false);
  const reducedMotion = useReducedMotion();
  const lineAnimation = getChartAnimation('line', reducedMotion ?? false);

  return (
    <main className="page-frame showcase-page" data-page-accent="global-overview">
      <PageHeader
        description="A development-only reference for the reusable AERIQ design system."
        eyebrow="AERIQ / DEVELOPMENT TOOLS"
        icon={LayoutDashboard}
        title="Component showcase"
      />
      <p className="showcase-disclaimer">
        Synthetic demonstration values only — not live aviation observations or
        production data.
      </p>

      <div className="showcase">
        <section aria-labelledby="tokens-title" className="showcase__section">
          <SectionHeader
            description="Typography, palette, and current page accent tokens."
            id="tokens-title"
            title="Design tokens"
          />
          <Card className="showcase-token-card">
            <h3>Typography sample</h3>
            <p className="showcase-token-card__large">Aviation intelligence</p>
            <p className="showcase-token-card__numbers">12,345.67 · 08:42 UTC</p>
            <div className="showcase__row">
              <Badge>Neutral</Badge>
              <Badge tone="accent">Page accent</Badge>
              <Badge tone="success">Success</Badge>
              <Badge tone="warning">Warning</Badge>
              <Badge tone="error">Error</Badge>
              <span className="showcase-color-token">
                <span className="showcase-color-token__swatch showcase-color-token__swatch--ivory" />
                Titanium Mist
              </span>
              <span className="showcase-color-token">
                <span className="showcase-color-token__swatch showcase-color-token__swatch--charcoal" />
                Runway Charcoal
              </span>
              <span className="showcase-color-token">
                <span className="showcase-color-token__swatch showcase-color-token__swatch--silver" />
                Titanium Silver
              </span>
            </div>
          </Card>
        </section>

        <section aria-labelledby="controls-title" className="showcase__section">
          <SectionHeader id="controls-title" title="Buttons and inputs" />
          <div className="showcase__row">
            <Button>Primary</Button>
            <Button variant="secondary">Secondary</Button>
            <Button variant="outline">Outline</Button>
            <Button variant="ghost">Ghost</Button>
            <Button variant="danger">Danger</Button>
            <Button disabled>Disabled</Button>
            <IconButton icon={Search} label="Search samples" variant="outline" />
            <Tooltip content="A keyboard-focusable tooltip">
              <span className="tooltip-sample">Focus or hover for a tooltip</span>
            </Tooltip>
          </div>
          <div className="showcase__fields">
            <SearchInput label="Search synthetic values" placeholder="Search..." />
            <Select label="Sample period" options={options} defaultValue="day" />
          </div>
          <Tabs
            items={showcaseTabs}
            label="Showcase examples"
            onValueChange={setActiveTab}
            value={activeTab}
          />
          <Button onClick={() => setModalOpen(true)} variant="outline">
            Open modal example
          </Button>
          <Modal
            isOpen={modalOpen}
            onClose={() => setModalOpen(false)}
            title="Accessible modal"
          >
            <p>Escape closes this dialog and keyboard focus stays contained.</p>
            <Button onClick={() => setModalOpen(false)}>Close</Button>
          </Modal>
        </section>

        <section aria-labelledby="metrics-title" className="showcase__section">
          <SectionHeader id="metrics-title" title="Analytical components" />
          <StaggeredGrid className="kpi-grid" label="Synthetic KPI examples">
            <StaggerItem>
              <KPICard
                comparisonLabel="Synthetic comparison"
                icon={Plane}
                sparkline={[3, 5, 4, 8, 7, 9]}
                title="Synthetic metric"
                trend={{ label: 'illustrative', tone: 'positive', value: 4.2 }}
                unit="units"
                value={1284}
              />
            </StaggerItem>
            <StaggerItem>
              <KPICard
                icon={X}
                title="Unavailable metric"
                value={null}
              />
            </StaggerItem>
            <StaggerItem>
              <KPICard loading title="Sample metric" value={null} />
            </StaggerItem>
          </StaggeredGrid>
          <div className="showcase__row showcase__row--align-start">
            <div className="showcase__gauge">
              <Gauge label="Synthetic capacity" max={100} unit="%" value={72} />
            </div>
            <div className="showcase__progress">
              <ProgressBar label="Synthetic completion" value={72} />
              <ProgressBar
                label="Warning threshold example"
                tone="warning"
                value={44}
              />
            </div>
            <div className="showcase__row">
              <StatusIndicator label="Ready" status="success" />
              <StatusIndicator label="Attention" status="warning" />
              <StatusIndicator label="Unavailable" status="error" />
            </div>
          </div>
        </section>

        <section aria-labelledby="table-title" className="showcase__section">
          <SectionHeader id="table-title" title="Table components" />
          <DataTable
            caption="Synthetic showcase table"
            columns={sampleColumns}
            getRowKey={(row) => row.id}
            rows={sampleRows}
          />
        </section>

        <section aria-labelledby="chart-title" className="showcase__section">
          <SectionHeader id="chart-title" title="Chart container" />
          <ChartCard
            description="An illustrative chart surface; no real dataset is used."
            title="Synthetic series"
          >
            <ResponsiveChart label="Synthetic line chart" height={240}>
              <LineChart accessibilityLayer data={sampleChartData}>
                <CartesianGrid {...chartGridProps} />
                <XAxis dataKey="sample" {...chartAxisProps} />
                <YAxis
                  {...chartAxisProps}
                  tickFormatter={(value: number) => formatAxisTick(value, 'units')}
                />
                <RechartsTooltip
                  content={<ChartTooltip unit="units" />}
                  {...chartTooltipProps}
                />
                <Line
                  dataKey="value"
                  dot={false}
                  {...chartAccentOutlineProps}
                  {...lineAnimation}
                  type="monotone"
                />
                <Line
                  dataKey="value"
                  dot={false}
                  {...chartPageAccentProps}
                  type="monotone"
                  {...lineAnimation}
                />
              </LineChart>
            </ResponsiveChart>
            <ChartLegend
              items={[
                { label: 'Synthetic series' },
                { color: 'var(--color-semantic-warning)', dashed: true, label: 'Reference' },
              ]}
            />
          </ChartCard>
        </section>

        <section aria-labelledby="states-title" className="showcase__section">
          <SectionHeader
            id="states-title"
            title="Loading, empty, and error states"
          />
          <div className="showcase-grid">
            <Card className="showcase-state-card">
              <h3>Loading</h3>
              <LoadingState label="Loading synthetic sample" lines={2} />
              <Skeleton height="2.5rem" variant="rectangular" width="100%" />
            </Card>
            <Card className="showcase-state-card">
              <EmptyState
                description="No synthetic records were selected."
                title="Empty state"
              />
            </Card>
            <Card className="showcase-state-card">
              <ErrorState
                description="Example error presentation; no request was made."
                title="Error state"
              />
            </Card>
            <Card className="showcase-state-card">
              <DataUnavailable description="No demonstration value was provided." />
            </Card>
          </div>
        </section>

        <section aria-labelledby="themes-title" className="showcase__section">
          <SectionHeader
            description="Each route accent is applied through its page theme token."
            id="themes-title"
            title="Page accent themes"
          />
          <div className="showcase-grid">
            {PAGE_ROUTES.map((page, index) => {
              const PageIcon = page.icon;

              return (
                <div
                  className="showcase__theme"
                  data-page-accent={page.accent}
                  key={page.path}
                >
                  <h3>
                    <span aria-hidden="true" className="showcase__accent-swatch" />
                    <PageIcon
                      aria-hidden="true"
                      color="var(--page-accent)"
                      size={18}
                    />
                    {page.name}
                  </h3>
                  <KPICard
                    icon={PageIcon}
                    title="Synthetic sample"
                    value={(index + 1) * 125}
                  />
                </div>
              );
            })}
          </div>
        </section>
      </div>
    </main>
  );
}
