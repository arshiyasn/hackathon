import { Link } from 'react-router-dom';
import { BrandLogo } from '../common/BrandLogo';

export function Footer() {
  return (
    <footer className="bg-navy text-slate-300 mt-auto">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-10 items-start">
          <div className="md:col-span-2">
            <BrandLogo dark />
            <p className="text-sm text-slate-400 mt-4 max-w-lg leading-relaxed">
              CivicFix AI empowers Andhra Pradesh residents to report public grievances with photo evidence and GPS
              accuracy, powered by automated verification, duplicate detection, SLA tracking, and transparent
              municipal resolution.
            </p>
          </div>

          <div className="md:justify-self-end">
            <h4 className="font-heading text-white font-semibold text-sm mb-3">Platform</h4>
            <ul className="space-y-2 text-sm text-slate-400">
              <li><Link to="/" className="hover:text-civic-cyan transition-colors">Home</Link></li>
              <li><Link to="/report" className="hover:text-civic-cyan transition-colors">Submit Complaint</Link></li>
              <li><Link to="/track" className="hover:text-civic-cyan transition-colors">Track Grievance</Link></li>
              <li><Link to="/dashboard" className="hover:text-civic-cyan transition-colors">Citizen Portal</Link></li>
            </ul>
          </div>
        </div>

        <div className="border-t border-slate-800 mt-10 pt-6 flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-slate-500">
          <span>© {new Date().getFullYear()} CivicFix AI — Andhra Pradesh Municipal Grievance Platform</span>
          <span>Smarter Complaints. A Cleaner, Better Andhra Pradesh.</span>
        </div>
      </div>
    </footer>
  );
}
