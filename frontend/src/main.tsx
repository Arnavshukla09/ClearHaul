import React from 'react';
import ReactDOM from 'react-dom/client';
import { createTheme, CssBaseline, ThemeProvider } from '@mui/material';
import './fonts.css';
import 'maplibre-gl/dist/maplibre-gl.css';
import './styles.css';
import App from './App';

const theme = createTheme({
  palette: {
    primary: { main: '#0d6966', dark: '#074c4b', contrastText: '#ffffff' },
    background: { default: '#f4f6f3', paper: '#fffefa' },
    text: { primary: '#193235', secondary: '#52686b' },
    error: { main: '#a13c40' },
  },
  typography: { fontFamily: '"Manrope Variable", sans-serif', button: { textTransform: 'none', fontWeight: 700 } },
  shape: { borderRadius: 10 },
  components: {
    MuiButton: { defaultProps: { disableElevation: true }, styleOverrides: { root: { minHeight: 42 } } },
    MuiTextField: { defaultProps: { size: 'small' } },
    MuiOutlinedInput: { styleOverrides: { root: { background: '#ffffff' } } },
    MuiToggleButton: { styleOverrides: { root: { textTransform: 'none', fontWeight: 700 } } },
    MuiTooltip: { defaultProps: { arrow: true } },
  },
});

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ThemeProvider theme={theme}><CssBaseline /><App /></ThemeProvider>
  </React.StrictMode>,
);
