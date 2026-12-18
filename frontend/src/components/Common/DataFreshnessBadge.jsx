import React, { useState } from 'react';
import {
  Radio,
  Sparkles,
  Archive,
  CalendarClock,
  Database,
  Clock,
  Sliders,
  AlertTriangle,
  WifiOff,
  Info,
  ShieldCheck,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';

const GRADE_STYLES = {
  A: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
  B: 'bg-sky-500/15 text-sky-300 border-sky-500/40',
  C: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
  D: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
};

const STATUS_STYLES = {
  LIVE: {
    label: 'LIVE',
    classes: 'bg-emerald-950/90 text-emerald-300 border-emerald-500/40',
    dot: 'bg-emerald-400 animate-pulse',
    Icon: Radio,
  },
  FORECAST: {
    label: 'FORECAST',
    classes: 'bg-cyan-950/90 text-cyan-300 border-cyan-500/40',
    dot: 'bg-cyan-400',
    Icon: Sparkles,
  },
  HISTORICAL: {
    label: 'HISTORICAL',
    classes: 'bg-indigo-950/90 text-indigo-300 border-indigo-500/40',
    dot: 'bg-indigo-400',
    Icon: Archive,
  },
  'PERIODIC DATA': {
    label: 'PERIODIC DATA',
    classes: 'bg-sky-950/90 text-sky-300 border-sky-500/40',
    dot: 'bg-sky-400',
    Icon: CalendarClock,
  },
  CACHED: {
    label: 'CACHED',
    classes: 'bg-amber-950/90 text-amber-300 border-amber-500/40',
    dot: 'bg-amber-400',
    Icon: Database,
  },
  STALE: {
    label: 'STALE',
    classes: 'bg-orange-950/90 text-orange-300 border-orange-500/50',
    dot: 'bg-orange-400',
    Icon: Clock,
  },
  SIMULATED: {
    label: 'SIMULATED',
    classes: 'bg-purple-950/90 text-purple-300 border-purple-500/40',
    dot: 'bg-purple-400',
    Icon: Sliders,
  },
  UNAVAILABLE: {
    label: 'UNAVAILABLE',
    classes: 'bg-rose-950/90 text-rose-300 border-rose-500/50',
    dot: 'bg-rose-500',
    Icon: WifiOff,
  },
};

function resolveFreshnessCategory(freshness, overrideType) {
  if (overrideType && STATUS_STYLES[overrideType]) return overrideType;
  if (!freshness) return 'UNAVAILABLE';
  const dt = String(freshness.data_type || '').toLowerCase();
  const st = String(freshness.status || '').toLowerCase();

  if (dt === 'simulated' || st === 'simulated') return 'SIMULATED';
  if (dt === 'forecast') return 'FORECAST';
  if (dt.includes('historical') || dt.includes('static')) return 'HISTORICAL';
  if (dt.includes('periodic')) return 'PERIODIC DATA';
  if (dt === 'unavailable' || st === 'unavailable') return 'UNAVAILABLE';
  if (freshness.fallback_used) return 'HISTORICAL';
  if (st === 'stale' || (freshness.is_stale && !freshness.is_live)) return 'STALE';
  if (st === 'cached' || dt === 'cached') return 'CACHED';
  if (freshness.is_live === true) return 'LIVE';
  return 'CACHED';
}

export const DataFreshnessBadge = ({ freshness, status, className = '' }) => {
  const category = resolveFreshnessCategory(freshness, status);
  const spec = STATUS_STYLES[category] || STATUS_STYLES.UNAVAILABLE;
  const Icon = spec.Icon;

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full border text-[10px] font-bold tracking-wider uppercase ${spec.classes} ${className}`}
      title={freshness?.source || spec.label}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${spec.dot}`} />
      <Icon className="w-3 h-3" />
      <span>{spec.label}</span>
    </span>
  );
};

export const FreshnessMetadataBar = ({
  freshness,
  status,
  updateFrequency,
  limitation,
  extraNote,
  compact = false,
}) => {
  const [showDrawer, setShowDrawer] = useState(false);
  const category = resolveFreshnessCategory(freshness, status);
  const showWarning =
    freshness?.fallback_used ||
    category === 'STALE' ||
    category === 'UNAVAILABLE' ||
    (category === 'HISTORICAL' && freshness?.fallback_used);

  const obsDisplay = freshness?.observed_at || freshness?.observed_date || freshness?.baseline_reference_date || '--';
  const retDisplay = freshness?.last_updated || freshness?.retrieved_at_utc
    ? new Date(freshness.last_updated || freshness.retrieved_at_utc).toLocaleString([], { hour12: false })
    : freshness?.publication_date || null;
  const grade = freshness?.reliability_grade || (category === 'LIVE' ? 'A' : category === 'FORECAST' || category === 'HISTORICAL' ? 'B' : category === 'CACHED' || category === 'STALE' ? 'C' : 'D');
  const gradeClass = GRADE_STYLES[grade] || GRADE_STYLES.C;
  const spatialRes = freshness?.spatial_resolution || 'District centroid / regional grid';
  const missingPct = freshness?.missing_pct !== undefined && freshness?.missing_pct !== null ? `${freshness.missing_pct}%` : '0.0%';

  return (
    <div className="space-y-2">
      <div
        className={`flex flex-wrap items-center justify-between gap-2 px-3.5 py-2 rounded-xl bg-slate-900/80 border border-slate-800 text-[11px] text-slate-300 ${compact ? 'py-1.5' : ''}`}
      >
        <div className="flex flex-wrap items-center gap-2">
          <DataFreshnessBadge freshness={freshness} status={status} />
          <span
            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[10px] font-bold font-mono ${gradeClass}`}
            title="Data Reliability Grade (A=High Live, B=Forecast/Reanalysis, C=Fallback/Stale, D=Simulated/Unavailable)"
          >
            <ShieldCheck className="w-3 h-3" />
            Grade {grade}
          </span>
          <span className="font-semibold text-slate-200">
            {freshness?.source || 'Source metadata pending'}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-3 font-mono text-[10px] text-slate-400">
          <span>
            Obs Date: <strong className="text-slate-200">{obsDisplay}</strong>
          </span>
          {retDisplay && (
            <span>
              Updated: <strong className="text-slate-200">{retDisplay}</strong>
            </span>
          )}
          {freshness?.soil_moisture_date && (
            <span>
              Soil Moisture: <strong className="text-sky-300">{freshness.soil_moisture_date}</strong>
            </span>
          )}
          {updateFrequency && (
            <span>
              Cadence: <strong className="text-slate-200">{updateFrequency}</strong>
            </span>
          )}
          <button
            type="button"
            onClick={() => setShowDrawer((v) => !v)}
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-800 hover:bg-slate-700 text-cyan-300 border border-slate-700 font-sans font-semibold cursor-pointer transition-colors"
          >
            <span>Provenance</span>
            {showDrawer ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </button>
        </div>
      </div>

      {showDrawer && (
        <div className="p-3 rounded-xl bg-slate-950/90 border border-cyan-500/30 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 text-[11px]">
          <div>
            <div className="text-[10px] uppercase text-slate-500">Data Source</div>
            <div className="font-semibold text-slate-200 truncate" title={freshness?.source || ''}>{freshness?.source || '--'}</div>
          </div>
          <div>
            <div className="text-[10px] uppercase text-slate-500">Data Type</div>
            <div className="font-mono text-cyan-300 uppercase">{String(freshness?.data_type || category).replace(/_/g, ' ')}</div>
          </div>
          <div>
            <div className="text-[10px] uppercase text-slate-500">Spatial Resolution</div>
            <div className="font-mono text-slate-200">{spatialRes}</div>
          </div>
          <div>
            <div className="text-[10px] uppercase text-slate-500">Last Updated</div>
            <div className="font-mono text-slate-200">{retDisplay || obsDisplay}</div>
          </div>
          <div>
            <div className="text-[10px] uppercase text-slate-500">Missingness</div>
            <div className="font-mono text-amber-300">{missingPct}</div>
          </div>
          <div>
            <div className="text-[10px] uppercase text-slate-500">Reliability Grade</div>
            <div className="font-mono font-bold text-white">Grade {grade}</div>
          </div>
        </div>
      )}

      {showWarning && (
        <div className="flex items-start gap-2 px-3.5 py-2 rounded-xl bg-amber-950/60 border border-amber-500/40 text-amber-200 text-[11px]">
          <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
          <div>
            <strong>Notice:</strong>{' '}
            {freshness?.fallback_used
              ? `Live upstream provider was unreachable; displaying authentic archived observation (${obsDisplay}) with original dates preserved (NOT live weather).`
              : category === 'STALE'
              ? `Observation is delayed/stale (observed ${obsDisplay}). Live background sync will refresh automatically when Open-Meteo responds.`
              : 'Live weather telemetry is currently unavailable.'}
          </div>
        </div>
      )}

      {(extraNote || limitation || freshness?.note || freshness?.confidence_note || freshness?.telemetry_limitation) && !compact && (
        <div className="flex items-start gap-2 px-3 py-1.5 rounded-lg bg-slate-950/60 border border-slate-800/80 text-slate-400 text-[10px]">
          <Info className="w-3.5 h-3.5 text-slate-500 shrink-0 mt-0.5" />
          <span>{extraNote || limitation || freshness?.note || freshness?.confidence_note || freshness?.telemetry_limitation}</span>
        </div>
      )}
    </div>
  );
};

export default DataFreshnessBadge;
