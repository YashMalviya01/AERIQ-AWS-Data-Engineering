import { QueryClient } from '@tanstack/react-query';
import { DASHBOARD_STALE_TIME, shouldRetryApiRequest } from './queries';

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: DASHBOARD_STALE_TIME,
        gcTime: 30 * 60 * 1000,
        refetchInterval: false,
        refetchOnWindowFocus: false,
        refetchOnReconnect: false,
        retry: shouldRetryApiRequest,
      },
    },
  });
}

export const queryClient = createQueryClient();
