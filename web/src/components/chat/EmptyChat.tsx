'use client';

interface EmptyChatProps {
  onNewChat: () => void;
}

export function EmptyChat({ onNewChat }: EmptyChatProps) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center p-8">
      {/* Icon */}
      <div className="mb-6 flex h-16 w-16 items-center justify-center rounded-2xl bg-[#eef1ff]">
        <svg
          xmlns="http://www.w3.org/2000/svg"
          width="30"
          height="30"
          viewBox="0 0 24 24"
          fill="none"
          stroke="#5f66f8"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
        </svg>
      </div>

      <h2 className="mb-2 text-2xl font-semibold text-[#0f172a]">
        Welcome to Flowabot
      </h2>
      <p className="mb-8 max-w-sm text-center text-sm text-[#64748b]">
        Start a new conversation and our AI assistant will be ready to help you
        right away.
      </p>

      <button
        type="button"
        onClick={onNewChat}
        className="flex items-center gap-2 rounded-xl bg-[#5f66f8] px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-[#4f57ee]"
      >
        <svg
          xmlns="http://www.w3.org/2000/svg"
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M12 5v14M5 12h14" />
        </svg>
        Start new chat
      </button>

      <div className="mt-10 grid grid-cols-1 gap-3 sm:grid-cols-3 max-w-xl w-full">
        {[
          {
            title: 'Quick answers',
            body: 'Get instant responses to your questions',
          },
          { title: '24/7 available', body: 'Support whenever you need it' },
          {
            title: 'Human handoff',
            body: 'Connect to a real agent when needed',
          },
        ].map((card) => (
          <div
            key={card.title}
            className="rounded-xl border border-[#e4e7f0] bg-[#f8faff] p-4"
          >
            <h3 className="mb-1 text-sm font-semibold text-[#1e293b]">
              {card.title}
            </h3>
            <p className="text-xs text-[#64748b]">{card.body}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
