import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Brain,
  CheckCircle2,
  Clock,
  CopyCheck,
  FileText,
  Layers,
  MapPin,
  Search,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { Footer } from '../../components/layout/Footer';
import { PublicNavbar } from '../../components/layout/PublicNavbar';
import { ErrorBanner } from '../../components/common/States';
import { analyticsService } from '../../services/analyticsService';
import { extractErrorMessage } from '../../utils/formatters';

export function LandingPage() {
  const [stats, setStats] = useState(null);
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    async function loadData() {
      setLoading(true);
      setError('');
      try {
        const [statsRes, healthRes] = await Promise.all([
          analyticsService.getPublicStats(),
          analyticsService.getHealth().catch(() => null),
        ]);
        if (!active) return;
        setStats(statsRes);
        setHealth(healthRes);
      } catch (err) {
        if (!active) return;
        setError(extractErrorMessage(err, 'Unable to load live statistics from backend.'));
      } finally {
        if (active) setLoading(false);
      }
    }
    loadData();
    return () => {
      active = false;
    };
  }, []);

  const features = [
    {
      icon: MapPin,
      title: 'GPS-Pinned Reporting',
      desc: 'Pin exact Andhra Pradesh street coordinates on OpenStreetMap alongside ward details and photograph evidence.',
      color: 'text-civic-teal bg-teal-50 border-teal-100',
    },
    {
      icon: Brain,
      title: 'Automated AI Verification',
      desc: 'Image quality checks, TF-IDF Logistic Regression NLP classification, and confidence scoring on every submission.',
      color: 'text-civic-purple bg-purple-50 border-purple-100',
    },
    {
      icon: CopyCheck,
      title: 'Multi-Signal Duplicate Guard',
      desc: 'Combines perceptual image hashing, Haversine GPS radius, and text similarity to flag repeat complaints.',
      color: 'text-civic-cyan bg-cyan-50 border-cyan-100',
    },
    {
      icon: ShieldCheck,
      title: 'Human-in-the-Loop Review',
      desc: 'Low-confidence, blurry, or duplicate reports are transparently routed to administrators for manual verification.',
      color: 'text-blue-600 bg-blue-50 border-blue-100',
    },
    {
      icon: Layers,
      title: 'Department Workflow',
      desc: 'Admins route grievances to Andhra Pradesh municipal departments with priority tiers and real-time officer updates.',
      color: 'text-emerald-600 bg-emerald-50 border-emerald-100',
    },
    {
      icon: TrendingUp,
      title: 'Live Civic Analytics',
      desc: 'Database-driven resolution metrics, category breakdowns, and monthly trends power transparent governance.',
      color: 'text-amber-600 bg-amber-50 border-amber-100',
    },
  ];

  const steps = [
    { num: '01', title: 'Report Issue', desc: 'Select category, describe the grievance, pin the location, and upload photo evidence.' },
    { num: '02', title: 'AI Verification', desc: 'The backend analyzes image quality, classifies text, checks duplicates, and scores confidence.' },
    { num: '03', title: 'Department Action', desc: 'Municipal admins assign the right department and field officers post resolution progress.' },
    { num: '04', title: 'Track Resolution', desc: 'Follow every status change via your unique tracking ID from submission to closure.' },
  ];

  const aiCaps = health?.ai_capabilities;

  return (
    <div className="min-h-screen flex flex-col bg-civic-bg">
      <PublicNavbar />

      {/* HERO */}
      <section className="relative overflow-hidden bg-gradient-to-br from-navy via-[#13233d] to-[#0c3a44] text-white">
        <div
          aria-hidden="true"
          className="absolute -right-24 -top-24 w-96 h-96 rounded-full bg-civic-teal/20 blur-3xl pointer-events-none"
        />
        <div
          aria-hidden="true"
          className="absolute left-1/3 -bottom-24 w-80 h-80 rounded-full bg-civic-cyan/15 blur-3xl pointer-events-none"
        />

        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-20">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
            <div className="lg:col-span-7 space-y-6">
              <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/10 border border-white/15 text-xs font-semibold tracking-wide text-civic-cyan">
                <Sparkles className="w-3.5 h-3.5" />
                Smart Governance · AI-Powered · Andhra Pradesh
              </div>

              <h1 className="font-heading text-4xl sm:text-5xl lg:text-[54px] font-extrabold tracking-tight leading-[1.12]">
                Report. Verify. <span className="text-civic-cyan">Resolve.</span>
              </h1>

              <p className="text-base sm:text-lg text-slate-200 max-w-xl leading-relaxed">
                An AI-assisted public grievance redressal platform for Andhra Pradesh. Submit civic issues with
                photo evidence and GPS pins for faster verification, department routing, and transparent tracking.
              </p>

              <div className="flex flex-wrap gap-3 pt-1">
                <Link
                  to="/report"
                  className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl font-semibold text-sm text-white bg-civic-teal hover:bg-civic-teal-dark shadow-lg transition-colors"
                >
                  Submit Complaint
                  <ArrowRight className="w-4 h-4" />
                </Link>
                <Link
                  to="/track"
                  className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl font-semibold text-sm text-white bg-white/10 hover:bg-white/20 border border-white/20 transition-colors"
                >
                  <Search className="w-4 h-4" />
                  Track Complaint
                </Link>
              </div>
            </div>

            {/* Framed temple.jpg preserving exact 238:148 landscape ratio */}
            <div className="lg:col-span-5 flex justify-center">
              <div className="w-full max-w-md bg-white/10 backdrop-blur rounded-2xl p-3 border border-white/20 shadow-elevated">
                <div className="rounded-xl overflow-hidden bg-navy aspect-[238/148]">
                  <img
                    src="/images/temple.jpg"
                    alt="Andhra Pradesh temple heritage landmark"
                    className="w-full h-full object-contain"
                  />
                </div>
                <div className="mt-3 px-1 flex items-center justify-between text-xs text-slate-200">
                  <span className="font-semibold">Serving Andhra Pradesh Municipality</span>
                  <span className="text-civic-cyan font-medium">Andhra Pradesh</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* LIVE STATS BAR */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 -mt-8 relative z-20 w-full">
        {error && (
          <div className="mb-4">
            <ErrorBanner message={error} />
          </div>
        )}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="bg-white rounded-card border border-civic-border shadow-card p-5 flex items-center gap-4">
            <div className="w-12 h-12 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center shrink-0">
              <FileText className="w-6 h-6" />
            </div>
            <div>
              <div className="font-heading text-2xl font-extrabold text-navy">
                {loading ? '—' : stats?.total_complaints ?? '—'}
              </div>
              <div className="text-sm text-slate-500 font-medium">Complaints Recorded</div>
            </div>
          </div>

          <div className="bg-white rounded-card border border-civic-border shadow-card p-5 flex items-center gap-4">
            <div className="w-12 h-12 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center shrink-0">
              <CheckCircle2 className="w-6 h-6" />
            </div>
            <div>
              <div className="font-heading text-2xl font-extrabold text-navy">
                {loading ? '—' : stats ? `${stats.resolution_rate}%` : '—'}
              </div>
              <div className="text-sm text-slate-500 font-medium">
                Resolution Rate{stats ? ` (${stats.resolved_complaints} resolved)` : ''}
              </div>
            </div>
          </div>

          <div className="bg-white rounded-card border border-civic-border shadow-card p-5 flex items-center gap-4">
            <div className="w-12 h-12 rounded-xl bg-purple-50 text-civic-purple flex items-center justify-center shrink-0">
              <Clock className="w-6 h-6" />
            </div>
            <div>
              <div className="font-heading text-2xl font-extrabold text-navy">
                {loading ? '—' : stats ? `${stats.avg_resolution_hours} hrs` : '—'}
              </div>
              <div className="text-sm text-slate-500 font-medium">
                Avg. Resolution Time{stats ? ` · ${stats.active_departments} depts` : ''}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ABOUT & ANDHRA PRADESH PHOTOGRAPHS */}
      <section id="about" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20 w-full">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-5 space-y-4">
            <span className="text-xs font-bold uppercase tracking-wider text-civic-teal">
              About CivicFix AI
            </span>
            <h2 className="font-heading text-3xl font-bold text-navy leading-tight">
              Smarter Complaints. A Cleaner, Better Andhrapradesh.
            </h2>
            <p className="text-slate-600 leading-relaxed text-sm sm:text-base">
              CivicFix AI bridges citizens and Andhra Pradesh municipal departments with structured, verifiable
              grievance reporting. Every report is stored in a relational database with auditable AI
              verification records, status timelines, and open geographic visibility.
            </p>
            <div className="pt-2 flex flex-wrap gap-3">
              <Link
                to="/report"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-navy text-white text-sm font-semibold hover:bg-navy-light transition-colors"
              >
                Submit a Grievance
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to="/register"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl border border-slate-300 bg-white text-navy text-sm font-semibold hover:bg-slate-50 transition-colors"
              >
                Create Citizen Account
              </Link>
            </div>
          </div>

          {/* Original-aspect-ratio Andhra Pradesh photo gallery */}
          <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-12 gap-4 items-center">
            <div className="sm:col-span-7 space-y-4">
              <figure className="bg-white rounded-card border border-civic-border shadow-card p-3">
                <div className="rounded-lg overflow-hidden bg-slate-100 aspect-[192/175]">
                  <img
                    src="/images/andhra.jpg"
                    alt="Dhyana Buddha statue landmark in Andhra Pradesh"
                    className="w-full h-full object-contain"
                  />
                </div>
                <figcaption className="mt-2 px-1 flex items-center justify-between text-xs text-slate-600">
                  <span className="font-semibold text-navy">Civic Pride · Andhra Pradesh</span>
                  <span>Dhyana Buddha</span>
                </figcaption>
              </figure>
            </div>

            <div className="sm:col-span-5">
              <figure className="bg-white rounded-card border border-civic-border shadow-card p-3">
                <div className="rounded-lg overflow-hidden bg-slate-100 aspect-[2/3]">
                  <img
                    src="/images/gandikota.jpg"
                    alt="Gandikota canyon and river in Andhra Pradesh"
                    className="w-full h-full object-contain"
                  />
                </div>
                <figcaption className="mt-2 px-1 text-center text-xs text-slate-600">
                  <span className="font-semibold text-navy block">Gandikota Heritage</span>
                  <span>Protecting Our Region</span>
                </figcaption>
              </figure>
            </div>
          </div>
        </div>
      </section>

      {/* FEATURES */}
      <section id="features" className="bg-white border-y border-civic-border py-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-12">
            <span className="text-xs font-bold uppercase tracking-wider text-civic-teal">
              Platform Capabilities
            </span>
            <h2 className="font-heading text-3xl font-bold text-navy mt-1">
              Built for Real Municipal Operations
            </h2>
            <p className="text-slate-600 text-sm sm:text-base mt-2">
              Every module connects directly to the Flask API, SQLAlchemy ORM, Leaflet map engine, and
              automated AI verification pipeline.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {features.map((f) => {
              const Icon = f.icon;
              return (
                <div
                  key={f.title}
                  className="bg-civic-bg/60 rounded-card border border-civic-border p-6 hover:bg-white hover:shadow-card transition-all"
                >
                  <div className={`w-11 h-11 rounded-xl border flex items-center justify-center mb-4 ${f.color}`}>
                    <Icon className="w-5 h-5" />
                  </div>
                  <h3 className="font-heading font-semibold text-navy text-base">{f.title}</h3>
                  <p className="text-sm text-slate-600 mt-1.5 leading-relaxed">{f.desc}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20 w-full">
        <div className="text-center max-w-2xl mx-auto mb-12">
          <span className="text-xs font-bold uppercase tracking-wider text-civic-purple">
            Workflow
          </span>
          <h2 className="font-heading text-3xl font-bold text-navy mt-1">How CivicFix AI Works</h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {steps.map((s) => (
            <div key={s.num} className="bg-white rounded-card border border-civic-border shadow-card p-6 relative">
              <div className="font-heading text-3xl font-extrabold text-civic-teal/20 mb-2">{s.num}</div>
              <h3 className="font-heading font-semibold text-navy text-base">{s.title}</h3>
              <p className="text-sm text-slate-600 mt-1.5 leading-relaxed">{s.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* AI VERIFICATION EXPLANATION */}
      <section id="ai-verification" className="bg-navy text-white py-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
            <div className="lg:col-span-6 space-y-4">
              <span className="text-xs font-bold uppercase tracking-wider text-civic-cyan">
                Transparent AI Verification
              </span>
              <h2 className="font-heading text-3xl font-bold leading-tight">
                Honest, Multi-Signal Verification with Human Oversight
              </h2>
              <p className="text-sm sm:text-base text-slate-300 leading-relaxed">
                When a citizen submits a grievance, the backend runs image quality analysis, perceptual
                hashing for duplicate detection, NLP category classification, and confidence scoring.
                Uncertain or duplicate reports are automatically flagged for human review — never blindly rejected.
              </p>
            </div>

            <div className="lg:col-span-6 grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="rounded-xl bg-navy-light border border-slate-700 p-4">
                <div className="text-xs text-slate-400 mb-1">NLP Classifier</div>
                <div className="font-heading font-semibold text-white">TF-IDF + Logistic Regression</div>
                <div className="text-xs mt-1.5 font-medium text-emerald-400">
                  {aiCaps
                    ? aiCaps.sklearn_tfidf_logreg
                      ? 'Operational (scikit-learn)'
                      : 'Fallback TF-IDF active'
                    : 'Check backend health'}
                </div>
              </div>

              <div className="rounded-xl bg-navy-light border border-slate-700 p-4">
                <div className="text-xs text-slate-400 mb-1">Vision Model</div>
                <div className="font-heading font-semibold text-white">openai/clip-vit-base-patch32</div>
                <div
                  className={`text-xs mt-1.5 font-medium ${
                    aiCaps?.clip_enabled ? 'text-emerald-400' : 'text-amber-300'
                  }`}
                >
                  {aiCaps
                    ? aiCaps.clip_enabled
                      ? 'Enabled in runtime'
                      : 'Disabled (optional adapter)'
                    : 'Status unavailable'}
                </div>
              </div>

              <div className="rounded-xl bg-navy-light border border-slate-700 p-4">
                <div className="text-xs text-slate-400 mb-1">Image Analysis</div>
                <div className="font-heading font-semibold text-white">Pillow · NumPy · ImageHash</div>
                <div className="text-xs mt-1.5 font-medium text-civic-cyan">
                  Quality, blur, brightness & pHash
                </div>
              </div>

              <div className="rounded-xl bg-navy-light border border-slate-700 p-4">
                <div className="text-xs text-slate-400 mb-1">Duplicate Guard</div>
                <div className="font-heading font-semibold text-white">Multi-Signal Detector</div>
                <div className="text-xs mt-1.5 font-medium text-civic-cyan">
                  pHash + Haversine GPS + Cosine NLP
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* PRIVACY-FIRST ROLE PORTAL CALLOUT (Replaces Public Map to protect complaint coordinates) */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20 w-full">
        <div className="bg-white rounded-3xl border border-civic-border shadow-card p-8 sm:p-10 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-8 space-y-3">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-civic-teal">
              <ShieldCheck className="w-4 h-4" />
              Privacy-Protected Civic Monitoring
            </span>
            <h2 className="font-heading text-3xl font-bold text-navy">
              Built with Strict Role-Based Access Control
            </h2>
            <p className="text-sm sm:text-base text-slate-600 leading-relaxed max-w-2xl">
              To protect citizen privacy and grievance locations, the complete geospatial complaint map,
              heatmaps, and clustering tools are restricted exclusively to authorized Andhra Pradesh municipal
              officers and administrators. Citizens track only their own submitted reports.
            </p>
          </div>
          <div className="lg:col-span-4 flex flex-col sm:flex-row lg:flex-col gap-3">
            <Link
              to="/login"
              className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-civic-teal text-white text-sm font-semibold hover:bg-civic-teal-dark transition-colors"
            >
              Sign In to Your Portal
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link
              to="/register"
              className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl border border-slate-300 bg-white text-navy text-sm font-semibold hover:bg-slate-50 transition-colors"
            >
              Register as Citizen
            </Link>
          </div>
        </div>
      </section>

      <Footer />
    </div>
  );
}
