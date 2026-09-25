import { ImageResponse } from 'next/og';

export const alt = 'EuroBot — AI customer support for small teams';
export const size = { width: 1200, height: 630 };
export const contentType = 'image/png';

// Colours are the literal values of the tokens in globals.css — ImageResponse
// cannot read CSS variables.
export default function OpengraphImage() {
  return new ImageResponse(
    <div
      style={{
        width: '100%',
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        padding: 80,
        background: '#f5f2ed',
        color: '#1f1d1a',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 20 }}>
        <div
          style={{
            width: 64,
            height: 64,
            borderRadius: 20,
            background: '#1f1d1a',
            color: '#f5f2ed',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: 30,
            fontWeight: 700,
          }}
        >
          E
        </div>
        <div style={{ fontSize: 36, fontWeight: 600 }}>EuroBot</div>
      </div>
      <div
        style={{
          fontSize: 64,
          fontWeight: 600,
          lineHeight: 1.2,
          letterSpacing: -1.5,
          maxWidth: 900,
        }}
      >
        Your bot answers the easy nine out of ten. You keep the tenth.
      </div>
      <div style={{ fontSize: 28, color: '#6e6862' }}>
        AI customer support for small teams · Hosted in Germany
      </div>
    </div>,
    size
  );
}
