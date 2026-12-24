declare module 'react-globe.gl' {
  import type { ComponentType } from 'react';

  interface GlobeProps {
    [key: string]: unknown;
  }

  const Globe: ComponentType<GlobeProps>;
  export default Globe;
}
