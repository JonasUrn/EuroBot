import React from 'react';
import { createRoot } from 'react-dom/client';
import { WidgetApp } from './WidgetApp';
import widgetCss from './widget.css?inline';

// Capture before any async ops — null once script is deferred/async
const scriptTag = document.currentScript as HTMLScriptElement | null;

function bootstrap() {
  const enterpriseId = scriptTag?.getAttribute('data-enterprise-id') ?? '';
  const backendUrl = scriptTag?.getAttribute('data-backend') ?? '';

  if (!enterpriseId) {
    console.warn(
      '[Flowabot] Missing data-enterprise-id attribute on widget script.'
    );
    return;
  }

  if (backendUrl) {
    (window as { __FLOWABOT_BACKEND_URL__?: string }).__FLOWABOT_BACKEND_URL__ =
      backendUrl;
  }
  (window as { __FLOWABOT_WIDGET_MODE__?: boolean }).__FLOWABOT_WIDGET_MODE__ =
    true;

  const host = document.createElement('div');
  host.id = 'flowabot-widget';
  document.body.appendChild(host);

  const shadow = host.attachShadow({ mode: 'open' });

  const styleEl = document.createElement('style');
  styleEl.textContent = widgetCss;
  shadow.appendChild(styleEl);

  const mountEl = document.createElement('div');
  shadow.appendChild(mountEl);

  createRoot(mountEl).render(
    <React.StrictMode>
      <WidgetApp enterpriseId={enterpriseId} />
    </React.StrictMode>
  );
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', bootstrap);
} else {
  bootstrap();
}
