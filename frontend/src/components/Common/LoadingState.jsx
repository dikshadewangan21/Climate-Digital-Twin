import React from 'react';
import { RefreshCw, Shield } from 'lucide-react';

export const LoadingState = ({ message = 'Loading verified climate datasets & district indicators...' }) => {
  return (
    <div className="p-6 sm:p-8 rounded-xl bg-white border border-[#d5dfec] shadow-sm space-y-5 animate-in fade-in duration-300">
      <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="relative shrink-0">
            <div className="w-11 h-11 rounded-xl bg-[#0f2942] text-white flex items-center justify-center gigw-dark">
              <Shield className="w-5 h-5" />
            </div>
            <div className="absolute -bottom-1 -right-1 p-1 bg-white rounded-full border border-slate-300">
              <RefreshCw className="w-3 h-3 text-[#0f2942] animate-spin" />
            </div>
          </div>
          <div>
            <h4 className="text-sm font-bold text-[#0f2942] tracking-tight">
              Synchronizing Chhattisgarh Climate Decision Data
            </h4>
            <p className="text-xs text-slate-600 mt-0.5 max-w-md">{message}</p>
          </div>
        </div>
        <span className="px-2.5 py-1 rounded-full bg-slate-100 border border-slate-300 text-[10px] font-mono text-[#0f2942]">
          Fetching Authoritative Telemetry...
        </span>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[1, 2, 3, 4].map((idx) => (
          <div key={idx} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2.5 animate-pulse">
            <div className="h-2.5 w-20 rounded bg-slate-300" />
            <div className="h-6 w-28 rounded bg-slate-300" />
            <div className="h-2 w-16 rounded bg-slate-200" />
          </div>
        ))}
      </div>
    </div>
  );
};

export default LoadingState;
