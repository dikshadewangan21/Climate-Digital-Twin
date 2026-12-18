import React from 'react';
import { ShieldAlert, Database, Layers, Info } from 'lucide-react';

export const StatusFooter = ({ backendStatus }) => {
  return (
    <footer className="gigw-dark w-full bg-[#0f2942] border-t-4 border-[#f97316] text-xs text-slate-200 font-sans mt-auto">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
        {/* 1. Platform Modules */}
        <div className="space-y-2">
          <div className="flex items-center gap-2 font-bold text-white uppercase tracking-wider text-[11px]">
            <Layers className="w-3.5 h-3.5 text-amber-400" />
            <span>Platform Modules</span>
          </div>
          <ul className="space-y-1 text-[11px] text-slate-300">
            <li>• ST-GNN+LSTM &amp; CQR P10–P90 Forecasting</li>
            <li>• 33-District 3D GIS &amp; EnKF State Twin</li>
            <li>• Industry–Agriculture–Water Stress Nexus</li>
            <li>• Dynamic H-E-V-CC &amp; Corridor Logistics Risk</li>
          </ul>
        </div>

        {/* 2. Data Sources & Provenance */}
        <div className="space-y-2">
          <div className="flex items-center gap-2 font-bold text-white uppercase tracking-wider text-[11px]">
            <Database className="w-3.5 h-3.5 text-emerald-400" />
            <span>Data Sources &amp; Provenance</span>
          </div>
          <ul className="space-y-1 text-[11px] text-slate-300">
            <li>• IMD Thresholds &amp; 2025 Rainfall Validation</li>
            <li>• ERA5 / ERA5-Land Archive (2016–2026)</li>
            <li>• Open-Meteo Live NWP &amp; Copernicus GLO-90</li>
            <li>• MODIS MOD13Q1 VCI &amp; Verified Registry</li>
          </ul>
        </div>

        {/* 3. Scientific Disclaimers */}
        <div className="space-y-2">
          <div className="flex items-center gap-2 font-bold text-white uppercase tracking-wider text-[11px]">
            <ShieldAlert className="w-3.5 h-3.5 text-amber-400" />
            <span>Scientific Disclaimers</span>
          </div>
          <ul className="space-y-1 text-[11px] text-slate-300">
            <li>• Scenario outputs are simulations, not official forecasts.</li>
            <li>• 2016–2026 archive is not a 30-year WMO normal.</li>
            <li>• Unavailable feeds are labeled Data Unavailable.</li>
          </ul>
        </div>

        {/* 4. Prototype Attribution */}
        <div className="space-y-2">
          <div className="flex items-center gap-2 font-bold text-white uppercase tracking-wider text-[11px]">
            <Info className="w-3.5 h-3.5 text-cyan-300" />
            <span>Prototype Attribution</span>
          </div>
          <p className="text-[11px] text-slate-300 leading-relaxed">
            Chhattisgarh Climate Intelligence &amp; Decision-Support Prototype (Research Initiative — Not an Official Government Portal).
          </p>
          <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#0a1d30] border border-slate-600 text-[10px] font-mono">
            <span className={`w-2 h-2 rounded-full ${backendStatus ? 'bg-emerald-400' : 'bg-rose-400'}`} />
            <span className={backendStatus ? 'text-emerald-300 font-bold' : 'text-rose-300 font-bold'}>
              {backendStatus ? 'SYSTEM OPERATIONAL (33 DISTRICTS)' : 'GATEWAY OFFLINE'}
            </span>
          </div>
        </div>
      </div>

      <div className="bg-[#091c2e] border-t border-[#1e3a5f]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
          <span>© 2026 ClimateTwin AI Research Prototype · Chhattisgarh Multi-Sector Climate Twin</span>
          <span className="font-mono">GIGW-Inspired Decision Brief Interface</span>
        </div>
      </div>
    </footer>
  );
};

export default StatusFooter;
