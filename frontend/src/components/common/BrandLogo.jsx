export function BrandLogo({ dark = false, compact = false }) {
  return (
    <div className="flex items-center gap-2.5 select-none">
      <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-civic-teal to-civic-cyan flex items-center justify-center shadow-md shrink-0">
        <svg
          viewBox="0 0 24 24"
          className="w-5 h-5 text-white"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.1"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M3 21h18" />
          <path d="M5 21V7l7-4 7 4v14" />
          <path d="M9 12l2 2 4-4" />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className={`font-heading font-bold text-lg tracking-tight ${dark ? 'text-white' : 'text-navy'}`}>
            CivicFix <span className="text-civic-teal">AI</span>
          </div>
          <div className={`text-[10px] font-medium tracking-wide uppercase ${dark ? 'text-slate-400' : 'text-slate-500'}`}>
            Report · Verify · Resolve
          </div>
        </div>
      )}
    </div>
  );
}
