import React from 'react';
import {
  MapPin,
  RefreshCw,
  Menu,
  ChevronDown,
} from 'lucide-react';
import { NAV_ITEMS } from '../../utils/navItems';

export const Header = ({
  backendStatus,
  onRefresh,
  districts = [],
  activeDistrict,
  setActiveDistrict,
  activeTab,
  setActiveTab: _setActiveTab,
  setMobileOpen,
}) => {
  const currentNav = NAV_ITEMS.find((n) => n.id === activeTab) || {
    label: 'Climate Dashboard',
    group: 'Overview & Maps',
  };

  const handleDistrictChange = (e) => {
    const selected = districts.find((d) => d.id === e.target.value || d.name === e.target.value);
    if (selected && setActiveDistrict) {
      setActiveDistrict(selected);
    }
  };

  return (
    <header className="bg-slate-950/90 backdrop-blur-xl border-b border-slate-800/80 sticky top-0 z-30 h-16">
      <div className="h-full max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-4">
        {/* Left: Mobile hamburger & Breadcrumb Page Title */}
        <div className="flex items-center gap-3 min-w-0">
          <button
            onClick={() => setMobileOpen(true)}
            className="lg:hidden p-2 rounded-xl bg-slate-900 text-slate-300 hover:text-white hover:bg-slate-800 border border-slate-800 transition-colors"
            title="Open navigation menu"
          >
            <Menu className="w-5 h-5" />
          </button>

          <div className="min-w-0">
            {currentNav.group && (
              <div className="hidden sm:block text-[10px] uppercase tracking-widest font-bold text-cyan-400/90">
                {currentNav.group}
              </div>
            )}
            <h1 className="text-sm sm:text-base font-bold text-white tracking-tight font-heading truncate">
              {currentNav.label}
            </h1>
          </div>
        </div>

        {/* Right: District Selector, Feed Pill & Refresh */}
        <div className="flex items-center gap-2 sm:gap-3 shrink-0">
          <div className="relative flex items-center">
            <div className="absolute left-3 pointer-events-none text-cyan-400">
              <MapPin className="w-3.5 h-3.5" />
            </div>
            <select
              value={activeDistrict?.id || 'raipur'}
              onChange={handleDistrictChange}
              className="pl-8 pr-7 py-1.5 bg-slate-900 hover:bg-slate-800 text-slate-200 text-xs font-semibold rounded-xl border border-slate-800 focus:outline-none focus:ring-2 focus:ring-cyan-500/40 appearance-none cursor-pointer transition-all max-w-[140px] sm:max-w-[200px] truncate"
            >
              {districts.map((d) => (
                <option key={d.id || d.name} value={d.id} className="bg-slate-900 text-white">
                  {d.name}
                </option>
              ))}
            </select>
            <ChevronDown className="w-3.5 h-3.5 absolute right-2.5 pointer-events-none text-slate-400" />
          </div>

          <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-slate-800 text-[11px]">
            <span
              className={`w-2 h-2 rounded-full ${
                backendStatus ? 'bg-emerald-400 shadow-[0_0_8px_#34d399]' : 'bg-rose-500'
              }`}
            />
            <span className={backendStatus ? 'text-slate-300 font-medium' : 'text-rose-400 font-medium'}>
              {backendStatus ? 'Twin API Connected' : 'Feed Offline'}
            </span>
          </div>

          {onRefresh && (
            <button
              onClick={onRefresh}
              className="p-2 rounded-xl bg-slate-900 hover:bg-cyan-500/10 hover:text-cyan-400 text-slate-400 border border-slate-800 transition-all cursor-pointer"
              title="Refresh climate state"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>
    </header>
  );
};

export default Header;
