import { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { ROLE_HOME_ROUTE } from '../../utils/constants';
import { BrandLogo } from '../common/BrandLogo';

export function PublicNavbar() {
  const [open, setOpen] = useState(false);
  const { isAuthenticated, user, logout } = useAuth();
  const navigate = useNavigate();

  const canViewMap = isAuthenticated && (user?.role === 'admin' || user?.role === 'officer');

  const navLinks = [
    { label: 'Home', to: '/' },
    { label: 'Track', to: '/track' },
    ...(canViewMap ? [{ label: 'Complaint Map', to: '/map' }] : []),
  ];

  const handleDashboard = () => {
    navigate(ROLE_HOME_ROUTE[user?.role] || '/dashboard');
  };

  return (
    <header className="sticky top-0 z-40 bg-white/95 backdrop-blur border-b border-civic-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <Link to="/" className="shrink-0">
          <BrandLogo />
        </Link>

        <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-slate-600">
          {navLinks.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                isActive ? 'text-civic-teal font-semibold' : 'hover:text-navy transition-colors'
              }
            >
              {item.label}
            </NavLink>
          ))}
          <a href="/#about" className="hover:text-navy transition-colors">
            About
          </a>
          <a href="/#features" className="hover:text-navy transition-colors">
            Features
          </a>
          <a href="/#ai-verification" className="hover:text-navy transition-colors">
            AI Engine
          </a>
        </nav>

        <div className="hidden md:flex items-center gap-3">
          {isAuthenticated ? (
            <>
              <button
                type="button"
                onClick={handleDashboard}
                className="px-4 py-2 rounded-lg text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark transition-colors"
              >
                Dashboard
              </button>
              <button
                type="button"
                onClick={() => {
                  logout();
                  navigate('/');
                }}
                className="px-3 py-2 rounded-lg text-sm font-medium text-slate-600 hover:bg-slate-100"
              >
                Logout
              </button>
            </>
          ) : (
            <>
              <Link
                to="/login"
                className="px-4 py-2 rounded-lg text-sm font-semibold text-navy hover:bg-slate-100 transition-colors"
              >
                Login
              </Link>
              <Link
                to="/register"
                className="px-4 py-2 rounded-lg text-sm font-semibold text-white bg-navy hover:bg-navy-light transition-colors"
              >
                Register
              </Link>
            </>
          )}
        </div>

        <button
          type="button"
          className="md:hidden p-2 rounded-lg text-navy hover:bg-slate-100"
          onClick={() => setOpen((prev) => !prev)}
          aria-label="Toggle menu"
        >
          {open ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </div>

      {open && (
        <div className="md:hidden border-t border-civic-border bg-white px-4 py-4 space-y-2">
          {navLinks.map((item) => (
            <Link
              key={item.to}
              to={item.to}
              onClick={() => setOpen(false)}
              className="block px-3 py-2 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-100"
            >
              {item.label}
            </Link>
          ))}
          <a
            href="/#about"
            onClick={() => setOpen(false)}
            className="block px-3 py-2 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-100"
          >
            About
          </a>
          <div className="pt-2 border-t border-slate-100 flex flex-col gap-2">
            {isAuthenticated ? (
              <>
                <button
                  type="button"
                  onClick={() => {
                    setOpen(false);
                    handleDashboard();
                  }}
                  className="w-full py-2.5 rounded-lg text-sm font-semibold text-white bg-civic-teal"
                >
                  Open Dashboard
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setOpen(false);
                    logout();
                    navigate('/');
                  }}
                  className="w-full py-2 rounded-lg text-sm font-medium text-slate-600 bg-slate-100"
                >
                  Logout
                </button>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  onClick={() => setOpen(false)}
                  className="w-full py-2.5 text-center rounded-lg text-sm font-semibold border border-slate-200 text-navy"
                >
                  Login
                </Link>
                <Link
                  to="/register"
                  onClick={() => setOpen(false)}
                  className="w-full py-2.5 text-center rounded-lg text-sm font-semibold text-white bg-navy"
                >
                  Register
                </Link>
              </>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
