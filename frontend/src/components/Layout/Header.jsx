import React, { useEffect, useState } from 'react';
import {
  MapPin,
  RefreshCw,
  Menu,
  ChevronDown,
  Download,
  Contrast,
  Clock,
} from 'lucide-react';
import { NAV_ITEMS } from '../../utils/navItems';
import { downloadResearchExportBundle } from '../../services/api';

const ClimateShieldEmblem = () => (
  <svg
    viewBox="0 0 44 44"
    className="w-10 h-10 shrink-0"
    aria-hidden="true"
    fill="none"
  >
    <path
      d="M22 3L38 9.5V21.5C38 31.2 31.2 38.4 22 41C12.8 38.4 6 31.2 6 21.5V9.5L22 3Z"
      fill="#0f2942"
      stroke="#1e3a5f"
      strokeWidth="1.5"
    />
    <path
      d="M22 6L35 11.4V21.3C35 29.2 29.5 35.1 22 37.4C14.5 35.1 9 29.2 9 21.3V11.4L22 6Z"
      stroke="#f97316"
      strokeWidth="1"
      strokeOpacity="0.6"
    />
    {/* Chhattisgarh Mountain Ridge & Plateau Contour */}
    <path
      d="M11 26L17.5 18.5L22 22.5L27.5 16L33 26H11Z"
      fill="#10b981"
      fillOpacity="0.85"
    />
    {/* Climate Raindrop & Spatial Telemetry Ring */}
    <path
      d="M22 10.5C22 10.5 25 14 25 16C25 17.65 23.66 19 22 19C20.34 19 19 17.65 19 16C19 14 22 10.5 22 10.5Z"
      fill="#38bdf8"
    />
    <circle cx="15" cy="14.5" r="1.4" fill="#fbbf24" />
    <circle cx="29" cy="14.5" r="1.4" fill="#fbbf24" />
  </svg>
);

export const Header = ({
  backendStatus,
  onRefresh,
  districts = [],
  activeDistrict,
  setActiveDistrict,
  activeTab,
  setActiveTab: _setActiveTab,
  setMobileOpen,
  fontScale = 'md',
  setFontScale,
  highContrast = false,
  setHighContrast,
}) => {
  const [istTime, setIstTime] = useState('');
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    const updateClock = () => {
      try {
        const formatted = new Intl.DateTimeFormat('en-IN', {
          timeZone: 'Asia/Kolkata',
          day: '2-digit',
          month: 'short',
          year: 'numeric',
          hour: '2-digit',
          minute: '2-digit',
          hour12: false,
        }).format(new Date());
        setIstTime(`${formatted} IST`);
      } catch {
        setIstTime('IST Synced');
      }
    };
    updateClock();
    const t = setInterval(updateClock, 30000);
    return () => clearInterval(t);
  }, []);

  const currentNav = NAV_ITEMS.find((n) => n.id === activeTab) || {
    label: 'Command Overview',
    group: 'Overview & Maps',
  };

  const handleDistrictChange = (e) => {
    const selected = districts.find((d) => d.id === e.target.value || d.name === e.target.value);
    if (selected && setActiveDistrict) {
      setActiveDistrict(selected);
    }
  };

  const handleQuickExport = async () => {
    setExporting(true);
    await downloadResearchExportBundle('markdown');
    setExporting(false);
  };

  return (
    <header className="sticky top-0 z-30 shadow-sm">
      {/* 1. GIGW Top Utility Strip (#0f2942 Deep Navy) */}
      <div className="gigw-dark bg-[#0f2942] text-slate-100 border-b border-[#1e3a5f] text-[11px]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-1.5 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-3">
            <span className="font-semibold tracking-wide text-white">
              Chhattisgarh 33-District Climate Command Prototype
            </span>
            <span className="hidden sm:inline text-slate-400">|</span>
            <span className="hidden sm:inline-flex items-center gap-1 font-mono text-slate-200 metric-num">
              <Clock className="w-3 h-3 text-amber-400" />
              {istTime}
            </span>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            {/* Accessibility Font Size Switcher */}
            {setFontScale && (
              <div className="flex items-center border border-slate-600 rounded overflow-hidden" aria-label="Font size controls">
                {[
                  { id: 'sm', label: 'A-' },
                  { id: 'md', label: 'A' },
                  { id: 'lg', label: 'A+' },
                ].map((f) => (
                  <button
                    key={f.id}
                    type="button"
                    onClick={() => setFontScale(f.id)}
                    className={`px-2 py-0.5 font-bold transition-colors cursor-pointer ${
                      fontScale === f.id
                        ? 'bg-white text-[#0f2942]'
                        : 'bg-transparent text-slate-200 hover:bg-[#1e3a5f]'
                    }`}
                    title={`Text size ${f.label}`}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
            )}

            {/* High Contrast Toggle */}
            {setHighContrast && (
              <button
                type="button"
                onClick={() => setHighContrast((v) => !v)}
                className={`inline-flex items-center gap-1 px-2 py-0.5 rounded border font-semibold transition-colors cursor-pointer ${
                  highContrast
                    ? 'bg-amber-400 text-[#0f2942] border-amber-300'
                    : 'bg-[#1e3a5f] text-slate-100 border-slate-600 hover:bg-slate-700'
                }`}
                title="Toggle High-Contrast Accessibility Mode"
              >
                <Contrast className="w-3 h-3" />
                <span className="hidden sm:inline">{highContrast ? 'Standard View' : 'High Contrast'}</span>
              </button>
            )}

            {/* Live API Indicator */}
            <div className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-[#0a1d30] border border-slate-600 font-mono">
              <span className={`w-2 h-2 rounded-full ${backendStatus ? 'bg-emerald-400' : 'bg-rose-400'}`} />
              <span className={backendStatus ? 'text-emerald-300 font-bold' : 'text-rose-300 font-bold'}>
                {backendStatus ? 'API LIVE' : 'OFFLINE'}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Subtle Saffron / Emerald / Navy Accent Line */}
      <div className="h-1 w-full bg-gradient-to-r from-[#f97316] via-[#0f2942] to-[#047857]" />

      {/* 2. Institutional Masthead (Crisp White) */}
      <div className="bg-white border-b border-[#d5dfec]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-3 flex flex-wrap items-center justify-between gap-3">
          {/* Left: Hamburger + Climate-Shield SVG + Institutional Title */}
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg bg-slate-100 text-[#0f2942] hover:bg-slate-200 border border-slate-300 transition-colors"
              title="Open navigation menu"
            >
              <Menu className="w-5 h-5" />
            </button>

            <ClimateShieldEmblem />

            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-base sm:text-lg font-extrabold text-[#0f2942] tracking-tight">
                  ClimateTwin AI
                </span>
                <span className="px-2 py-0.5 rounded bg-[#0f2942]/10 text-[#0f2942] text-[10px] font-bold uppercase tracking-wider border border-[#0f2942]/20">
                  {currentNav.label}
                </span>
              </div>
              <p className="text-[11px] sm:text-xs text-slate-600 truncate">
                District-Level Climate Intelligence &amp; Multi-Sector Decision Support System (Chhattisgarh)
              </p>
            </div>
          </div>

          {/* Right: 33-District Selector + Export Evidence + Refresh */}
          <div className="flex items-center gap-2 shrink-0">
            <div className="relative flex items-center">
              <div className="absolute left-2.5 pointer-events-none text-[#0f2942]">
                <MapPin className="w-3.5 h-3.5" />
              </div>
              <select
                value={activeDistrict?.id || 'raipur'}
                onChange={handleDistrictChange}
                className="pl-8 pr-7 py-1.5 bg-slate-50 hover:bg-slate-100 text-[#0f2942] text-xs font-bold rounded-lg border border-[#cbd5e1] focus:outline-none focus:ring-2 focus:ring-[#0f2942]/30 appearance-none cursor-pointer transition-colors max-w-[155px] sm:max-w-[205px] truncate"
              >
                {districts.map((d) => (
                  <option key={d.id || d.name} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
              <ChevronDown className="w-3.5 h-3.5 absolute right-2 pointer-events-none text-slate-500" />
            </div>

            <button
              type="button"
              onClick={handleQuickExport}
              disabled={exporting}
              className="gigw-dark hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#0f2942] hover:bg-[#1e3a5f] text-white text-xs font-semibold transition-colors cursor-pointer disabled:opacity-60"
              title="Download Research & Officer Evidence Pack (Markdown)"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{exporting ? 'Exporting...' : 'Export Evidence'}</span>
            </button>

            {onRefresh && (
              <button
                onClick={onRefresh}
                className="p-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-[#0f2942] border border-slate-300 transition-colors cursor-pointer"
                title="Refresh telemetry"
              >
                <RefreshCw className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>
      </div>
    </header>
  );
};

export default Header;
