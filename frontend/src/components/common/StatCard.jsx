export function StatCard({ icon: Icon, label, value, subtitle, accent = 'blue' }) {
  const accents = {
    blue: { bg: 'bg-blue-50', icon: 'text-blue-600', ring: 'border-blue-100' },
    amber: { bg: 'bg-amber-50', icon: 'text-amber-600', ring: 'border-amber-100' },
    green: { bg: 'bg-emerald-50', icon: 'text-emerald-600', ring: 'border-emerald-100' },
    purple: { bg: 'bg-purple-50', icon: 'text-civic-purple', ring: 'border-purple-100' },
    teal: { bg: 'bg-teal-50', icon: 'text-civic-teal', ring: 'border-teal-100' },
    cyan: { bg: 'bg-cyan-50', icon: 'text-civic-cyan', ring: 'border-cyan-100' },
  };
  const palette = accents[accent] || accents.blue;

  return (
    <div className="bg-white rounded-card border border-civic-border shadow-card p-5 flex items-center gap-4 hover:shadow-elevated transition-shadow">
      <div className={`w-12 h-12 rounded-xl border ${palette.bg} ${palette.ring} flex items-center justify-center shrink-0`}>
        <Icon className={`w-6 h-6 ${palette.icon}`} />
      </div>
      <div className="min-w-0">
        <div className="font-heading text-2xl font-bold text-navy leading-tight">{value}</div>
        <div className="text-sm font-medium text-slate-600 truncate">{label}</div>
        {subtitle && <div className="text-xs text-slate-400 mt-0.5 truncate">{subtitle}</div>}
      </div>
    </div>
  );
}
