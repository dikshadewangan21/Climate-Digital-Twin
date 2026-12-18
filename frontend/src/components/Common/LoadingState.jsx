import React from 'react';
import { RefreshCw, CloudSun } from 'lucide-react';

export const LoadingState = ({ message = 'Loading climate telemetry & spatial grids...' }) => {
  return (
    <div className="p-6 sm:p-8 rounded-3xl bg-slate-900/75 border border-slate-800/90 space-y-6 animate-in fade-in duration-300">
      <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="relative shrink-0">
            <div className="w-12 h-12 rounded-2xl bg-cyan-500/10 border border-cyan-500/30 flex items-center justify-center">
              <CloudSun className="w-6 h-6 text-cyan-400" />
            </div>
            <div className="absolute -bottom-1 -right-1 p-1 bg-slate-950 rounded-full border border-slate-800">
              <RefreshCw className="w-3 h-3 text-cyan-400 animate-spin" />
            </div>
          </div>
          <div>
            <h4 className="text-sm font-bold text-slate-100 font-heading tracking-tight">
              Synchronizing ClimateTwin Engine
            </h4>
            <p className="text-xs text-slate-400 mt-0.5 max-w-md">{message}</p>
          </div>
        </div>
        <span className="px-2.5 py-1 rounded-full bg-slate-950 border border-slate-800 text-[10px] font-mono text-cyan-300">
          Fetching Verified Datasets...
        </span>
      </div>

      {/* Subtle Structural Skeleton Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[1, 2, 3, 4].map((idx) => (
          <div key={idx} className="p-4 rounded-2xl bg-slate-950/60 border border-slate-800/70 space-y-2.5 animate-pulse">
            <div className="h-2.5 w-20 rounded bg-slate-800" />
            <div className="h-6 w-28 rounded bg-slate-800/90" />
            <div className="h-2 w-16 rounded bg-slate-800/60" />
          </div>
        ))}
      </div>
      <div className="h-40 w-full rounded-2xl bg-slate-950/50 border border-slate-800/60 animate-pulse" />
    </div>
  );
};

export default LoadingState;
