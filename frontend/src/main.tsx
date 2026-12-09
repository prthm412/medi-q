import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { ThemeProvider } from "@/components/theme-provider";
import { BackgroundFrame } from "@/components/background-frame";
import "@fontsource-variable/geist-mono/wght.css";
import "@fontsource-variable/space-grotesk/wght.css";
import "@fontsource-variable/doto/wght.css";
import "@fontsource-variable/bitcount-grid-single/wght.css";
import "@fontsource/cantarell/400.css";
import "@fontsource/cantarell/700.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import './index.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ThemeProvider>
      <BackgroundFrame />
      <div className="p-[13px] md:p-[21px]">
        <App />
      </div>
    </ThemeProvider>
  </StrictMode>,
)
