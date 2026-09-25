// Same mark as the app's AuthShell and sidebar: a dark tile with an "E".
export function BrandMark() {
  return (
    <div className="flex items-center gap-2.5">
      <div className="grid h-[30px] w-[30px] place-items-center rounded-[10px] bg-[var(--fg)] text-[12.5px] font-bold text-[var(--fg-inverse)]">
        E
      </div>
      <span className="text-[15px] font-semibold tracking-[-0.01em] text-[var(--fg)]">
        EuroBot
      </span>
    </div>
  );
}
