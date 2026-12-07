import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import 'maplibre-gl/dist/maplibre-gl.css';
import './gaya.css';
import App from './App';
import { bahasa } from './lib/i18n';

document.documentElement.lang = bahasa();
createRoot(document.getElementById('root')).render(<StrictMode><App /></StrictMode>);
