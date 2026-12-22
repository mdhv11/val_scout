import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createTheme, CssBaseline, ThemeProvider } from '@mui/material'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { App } from './App'

const theme = createTheme({
  palette: {
    mode: 'dark',
    primary: { main: '#78ead1' },
    secondary: { main: '#ffb685' },
    background: { default: '#11151a', paper: '#181f25' },
    text: { primary: '#f0f4f4', secondary: '#aab9bd' },
  },
  typography: {
    fontFamily: 'system-ui, sans-serif',
    h3: { fontWeight: 750, letterSpacing: '-0.055em' },
    h6: { fontWeight: 700, letterSpacing: '-0.025em' },
  },
  shape: { borderRadius: 12 },
})

const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 30_000 } } })
const root = document.getElementById('root')
if (!root) throw new Error('Missing app root')

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        <App />
      </ThemeProvider>
    </QueryClientProvider>
  </StrictMode>,
)
