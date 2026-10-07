import React from 'react';
import ReactDOM from 'react-dom/client';
import '@fontsource/ibm-plex-sans';
import '@fontsource/ibm-plex-mono';
import './styles/tokens.css';
import './styles/base.css';
import App from './App';

ReactDOM.createRoot(document.getElementById('root') as HTMLElement).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
