import React, { useState, useEffect, useCallback } from 'react';
import {
  ShieldCheck,
  AlertTriangle,
  Users,
  Sprout,
  Factory,
  Building2,
  Thermometer,
  CloudRain,
  Sun,
  CheckCircle2,
  RefreshCw,
} from 'lucide-react';
import { getCdssStateOverview } from '../services/api';
import { LoadingState } from '../components/Common/LoadingState';
import { ErrorState } from '../components/Common/ErrorState';
import { FreshnessMetadataBar } from '../components/Common/DataFreshnessBadge';

const TIER_STYLES = {
  WARNING: 'bg-rose-100 text-rose-800 border-rose-300',
  WATCH: 'bg-amber-100 text-amber-800 border-amber-300',
  ADVISORY: 'bg-sky-100 text-sky-800 border-sky-300',
  NORMAL: 'bg-emerald-100 text-emerald-800 border-emerald-300',
};

const ROLE_TABS = [
  { id: 'citizens_public', label: 'Citizens & Public', icon: Users },
  { id: 'farmers_agriculture', label: 'Farmers & Krishi', icon: Sprout },
  { id: 'industry_workers', label: 'Industry & Workers', icon: Factory },
  { id: 'district_administration', label: 'District Officers', icon: Building2 },
];

export default function DecisionSupportPage({ activeDistrict, setActiveDistrict }) {
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [roleTab, setRoleTab] = useState('citizens_public');
  const [selectedId, setSelectedId] = useState(activeDistrict?.id || 'korba');

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await getCdssStateOverview();
    if (res.success && res.data) {
      setOverview(res.data);
    } else {
      setError(res.error || 'Could not load Chhattisgarh Decision-Support overview.');
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (activeDistrict?.id) {
      setSelectedId(activeDistrict.id);
    }
  }, [activeDistrict?.id]);

  if (loading) return <LoadingState message="Synthesizing 33-district climate risks & action playbooks..." />;
  if (error) return <ErrorState message={error} onRetry={loadData} />;

  const districts = overview?.districts || [];
  const tierCounts = overview?.alert_tier_counts || {};
  const activeBriefRow = districts.find((d) => d.district_id === selectedId) || districts[0];
  const brief = activeBriefRow?.seven_questions_brief;

  const handleSelectDistrict = (did) => {
    setSelectedId(did);
    const row = districts.find((d) => d.district_id === did);
    if (row && setActiveDistrict) {
      setActiveDistrict({ id: row.district_id, name: row.district_name, lat: row.lat, lon: row.lon });
    }
  };

  return (
    <div className="space-y-6 pb-12">
      {/* Executive Header */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#0f2942]/10 text-[#0f2942] text-xs font-bold">
              <ShieldCheck className="w-3.5 h-3.5" />
              <span>CLIMATE DECISION-SUPPORT SYSTEM (CHHATTISGARH 33 DISTRICTS)</span>
            </div>
            <h1 className="text-2xl font-black text-[#0f2942] tracking-tight">
              District Action Brief &amp; Risk Playbook
            </h1>
            <p className="text-sm text-slate-600 max-w-3xl">
              Clear answers on what climate hazard is active, who is exposed, 7-day forecast severity, and practical actions for citizens, farmers, industry, and administration.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <select
              aria-label="Select District for Decision Brief"
              value={activeBriefRow?.district_id || 'korba'}
              onChange={(e) => handleSelectDistrict(e.target.value)}
              className="px-3.5 py-2 rounded-xl bg-slate-50 border border-slate-300 text-sm font-semibold text-slate-800"
            >
              {districts.map((d) => (
                <option key={d.district_id} value={d.district_id}>
                  #{d.state_rank} {d.district_name} ({d.alert_level})
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={loadData}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#0f2942] text-white text-xs font-bold hover:bg-[#1e3a5f] transition"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Refresh Brief
            </button>
          </div>
        </div>

        <FreshnessMetadataBar
          freshness={overview}
          title="CDSS Live & Multi-Source Telemetry State"
        />

        {/* 4 Alert Tier Cards */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2">
          {['WARNING', 'WATCH', 'ADVISORY', 'NORMAL'].map((tier) => (
            <div key={tier} className={`p-3.5 rounded-xl border ${TIER_STYLES[tier]} flex items-center justify-between`}>
              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider">{tier}</div>
                <div className="text-xs opacity-80">Districts</div>
              </div>
              <div className="text-2xl font-black tabular-nums">{tierCounts[tier] ?? 0}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Main Layout: Ranked Priority List + 7-Question Brief */}
      {activeBriefRow && brief && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Statewide Priority Watchlist */}
          <div className="lg:col-span-4 bg-white rounded-2xl border border-slate-200 shadow-sm p-4 space-y-3 h-fit">
            <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
              <h2 className="text-sm font-bold text-[#0f2942] uppercase tracking-wider">
                33-District Priority Rank
              </h2>
              <span className="text-[11px] text-slate-500 font-medium">Paddy Stage: {overview?.current_paddy_stage}</span>
            </div>
            <div className="space-y-1.5 max-h-[680px] overflow-y-auto pr-1">
              {districts.map((d) => {
                const active = d.district_id === activeBriefRow.district_id;
                return (
                  <button
                    key={d.district_id}
                    type="button"
                    onClick={() => handleSelectDistrict(d.district_id)}
                    className={`w-full text-left p-2.5 rounded-xl border transition flex items-center justify-between gap-2 ${
                      active
                        ? 'bg-[#0f2942] text-white border-[#0f2942]'
                        : 'bg-slate-50 hover:bg-slate-100 text-slate-800 border-slate-200'
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="text-xs font-bold truncate">
                        #{d.state_rank} {d.district_name}
                      </div>
                      <div className={`text-[11px] truncate ${active ? 'text-slate-300' : 'text-slate-500'}`}>
                        {d.dominant_hazard_label}
                      </div>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span className="text-xs font-mono font-bold tabular-nums">{d.composite_risk_score}</span>
                      <span className={`text-[10px] px-2 py-0.5 rounded-full font-bold border ${TIER_STYLES[d.alert_level]}`}>
                        {d.alert_level}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* 7-Question Brief Details */}
          <div className="lg:col-span-8 space-y-5">
            {/* Q1 + Q2 + Q5 Banner */}
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <span className="text-[11px] font-bold uppercase text-slate-500">
                    1 &amp; 2 · Active Situation &amp; Affected Scope ({brief.q2_affected_scope.state_severity_rank})
                  </span>
                  <h2 className="text-xl font-black text-[#0f2942] mt-0.5">
                    {brief.q1_what_is_happening.headline}
                  </h2>
                  <p className="text-sm text-slate-700 mt-1">{brief.q1_what_is_happening.summary}</p>
                </div>
                <span className={`px-3 py-1 rounded-full text-xs font-black border ${TIER_STYLES[activeBriefRow.alert_level]}`}>
                  {activeBriefRow.alert_level} · {activeBriefRow.composite_risk_score}/100
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-slate-500 flex items-center gap-1"><Thermometer className="w-3.5 h-3.5 text-rose-600" /> Temp / Heat Index</div>
                  <div className="font-bold text-slate-900 mt-1 text-sm tabular-nums">
                    {activeBriefRow.current_conditions.temperature_c}°C
                    {activeBriefRow.current_conditions.heat_index.heat_index_valid
                      ? ` (HI ${activeBriefRow.current_conditions.heat_index.heat_index_c}°C)`
                      : ''}
                  </div>
                  <div className="text-[10px] text-slate-500 mt-0.5">
                    {activeBriefRow.current_conditions.heat_index.category}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-slate-500 flex items-center gap-1"><CloudRain className="w-3.5 h-3.5 text-sky-600" /> Basin &amp; Elevation</div>
                  <div className="font-bold text-slate-900 mt-1 text-sm">{activeBriefRow.basin}</div>
                  <div className="text-[10px] text-slate-500 mt-0.5">{activeBriefRow.elevation_m}m · {activeBriefRow.sub_basin}</div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-slate-500 flex items-center gap-1"><Sun className="w-3.5 h-3.5 text-amber-600" /> Soil Moisture (0–7cm)</div>
                  <div className="font-bold text-slate-900 mt-1 text-sm tabular-nums">
                    {activeBriefRow.current_conditions.soil_moisture_0_to_7cm} m³/m³
                  </div>
                  <div className="text-[10px] text-slate-500 mt-0.5">
                    Date: {activeBriefRow.current_conditions.soil_moisture_date || 'Baseline'}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-slate-500">IMD Heat Cutoff</div>
                  <div className="font-bold text-slate-900 mt-1 text-sm tabular-nums">
                    {brief.q2_affected_scope.imd_heatwave_cutoff_c}°C
                  </div>
                  <div className="text-[10px] text-slate-500 mt-0.5">
                    {activeBriefRow.elevation_m >= 500 ? 'Hills Threshold' : 'Plains Threshold'}
                  </div>
                </div>
              </div>

              {/* 5 Domain Risk Bars (Q5) */}
              <div className="pt-2 space-y-2">
                <div className="text-xs font-bold uppercase text-slate-600">5 · Risk Severity Breakdown (0–100)</div>
                <div className="grid grid-cols-1 sm:grid-cols-5 gap-2.5">
                  {[
                    { key: 'heat_risk', label: 'Heat Risk', bar: 'bg-rose-500' },
                    { key: 'rain_flood_risk', label: 'Rain & Flood', bar: 'bg-sky-500' },
                    { key: 'drought_risk', label: 'Drought Risk', bar: 'bg-amber-500' },
                    { key: 'agricultural_risk', label: 'Agriculture', bar: 'bg-emerald-500' },
                    { key: 'industrial_risk', label: 'Industrial', bar: 'bg-indigo-500' },
                  ].map((dom) => {
                    const val = activeBriefRow.risk_domains[dom.key] ?? 0;
                    return (
                      <div key={dom.key} className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
                        <div className="flex justify-between text-[11px] font-bold text-slate-700">
                          <span>{dom.label}</span>
                          <span className="tabular-nums">{val}</span>
                        </div>
                        <div className="h-2 rounded-full bg-slate-200 overflow-hidden">
                          <div className={`h-full ${dom.bar}`} style={{ width: `${Math.min(100, val)}%` }} />
                        </div>
                      </div>
                    );
                  })}
                </div>
                <p className="text-[11px] text-slate-500 italic">{brief.q5_impact_severity.flood_disclaimer}</p>
              </div>
            </div>

            {/* Q3 + Q4: Vulnerable Groups & Next 7-Day Probabilistic Outlook */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-3">
                <div className="text-xs font-bold uppercase text-slate-600">3 · Who &amp; What is Vulnerable</div>
                <ul className="space-y-2 text-xs text-slate-700">
                  {brief.q3_who_is_vulnerable.vulnerable_groups.map((grp, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0 mt-0.5" />
                      <span>{grp}</span>
                    </li>
                  ))}
                </ul>
                {brief.q3_who_is_vulnerable.verified_industrial_facilities.length > 0 && (
                  <div className="pt-2 border-t border-slate-100">
                    <div className="text-[11px] font-bold text-slate-500 mb-1">Registered Industrial Assets:</div>
                    <div className="text-xs text-slate-700 space-y-0.5">
                      {brief.q3_who_is_vulnerable.verified_industrial_facilities.map((fn) => (
                        <div key={fn}>• {fn}</div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-3">
                <div className="text-xs font-bold uppercase text-slate-600">4 · What Could Happen Next (1–7 Days)</div>
                <p className="text-xs text-slate-700 leading-relaxed">{brief.q4_what_could_happen_next.outlook_summary}</p>
                <div className="space-y-1.5">
                  {brief.q4_what_could_happen_next.horizons.map((h) => (
                    <div key={h.horizon_days} className="p-2 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between text-xs tabular-nums">
                      <span className="font-bold text-[#0f2942]">+{h.horizon_days}d ({h.target_date})</span>
                      <span className="text-slate-700">
                        Max {h.tmax_c.p50}°C <span className="text-slate-400">({h.tmax_c.p10}–{h.tmax_c.p90})</span>
                      </span>
                      <span className="text-sky-700 font-semibold">
                        Rain {h.rain_mm.p50}mm <span className="text-slate-400">(P&gt;15: {Math.round((h.rain_exceedance_probs?.gt_15mm || 0) * 100)}%)</span>
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Q6: Practical Actions Playbook */}
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                <div className="text-xs font-bold uppercase text-slate-600">6 · Practical Action Playbook by Role</div>
                <div className="flex flex-wrap gap-1.5">
                  {ROLE_TABS.map((rt) => {
                    const Icon = rt.icon;
                    const active = roleTab === rt.id;
                    return (
                      <button
                        key={rt.id}
                        type="button"
                        onClick={() => setRoleTab(rt.id)}
                        className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                          active ? 'bg-[#0f2942] text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                        }`}
                      >
                        <Icon className="w-3.5 h-3.5" />
                        {rt.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {(brief.q6_practical_actions[roleTab] || []).map((act, idx) => (
                  <div key={idx} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-[#0f2942] flex items-center gap-1.5">
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                        {act.title}
                      </span>
                      <span className="text-[10px] px-2 py-0.5 rounded-full bg-white border border-slate-300 font-bold text-slate-700">
                        {act.priority}
                      </span>
                    </div>
                    <p className="text-xs text-slate-600 leading-relaxed">{act.detail}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Q7: Prediction Reliability & Scientific Caveats */}
            <div className="bg-slate-50 rounded-2xl border border-slate-200 p-5 space-y-2 text-xs text-slate-700">
              <div className="font-bold uppercase text-slate-600">7 · How Reliable is This Assessment?</div>
              <div>
                <strong>Data Source:</strong> {brief.q7_prediction_reliability.freshness_source} ·{' '}
                <strong>Grade:</strong> {brief.q7_prediction_reliability.reliability_grade} ·{' '}
                <strong>Input Distribution Check:</strong> {brief.q7_prediction_reliability.ood_assessment?.caveat}
              </div>
              <div>{brief.q7_prediction_reliability.validated_benchmarks_note}</div>
              <ul className="list-disc pl-5 text-slate-500 space-y-0.5">
                {brief.q7_prediction_reliability.unavailable_data_disclosures.map((d, idx) => (
                  <li key={idx}>{d}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
