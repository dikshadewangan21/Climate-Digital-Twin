import React, { useEffect, useState } from 'react';
import {
  ArrowRight,
  BrainCircuit,
  MapPin,
  Factory,
  Truck,
  Globe2,
  Database,
  CheckCircle2,
  Info,
  Sprout,
} from 'lucide-react';
import { ClimateAdvisoryTicker } from '../components/Common/ClimateAdvisoryTicker';
import {
  getDynamicVulnerability,
  getProvenanceQualitySummary,
  getVerificationRainfallRegimes,
} from '../services/api';

export const HomePage = ({ setActiveTab }) => {
  const [kpiStats, setKpiStats] = useState({
    highRiskCount: '--',
    reliabilityGrade: '--',
    missingPct: '--',
    cqrCoveragePct: '85.02%',
  });

  useEffect(() => {
    let cancelled = false;
    async function loadCommandStats() {
      const [vulnRes, provRes, regRes] = await Promise.all([
        getDynamicVulnerability(),
        getProvenanceQualitySummary(),
        getVerificationRainfallRegimes(),
      ]);
      if (cancelled) return;

      const flaggedCount = vulnRes.success
        ? (vulnRes.data?.districts || []).filter((d) => d.risk_tier === 'CRITICAL' || d.risk_tier === 'HIGH').length
        : '--';
      const grade = provRes.success ? (provRes.data?.statewide_reliability_grade || 'B') : '--';
      const missing = provRes.success ? `${provRes.data?.mean_missing_pct ?? 0}%` : '--';
      const cqr = regRes.success
        ? `${regRes.data?.locked_test_regime_benchmark?.standard_additive_cqr?.overall_picp_80_pct ?? 85.02}%`
        : '85.02%';

      setKpiStats({
        highRiskCount: flaggedCount,
        reliabilityGrade: grade,
        missingPct: missing,
        cqrCoveragePct: cqr,
      });
    }
    loadCommandStats();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="space-y-6 animate-in fade-in duration-300 pb-12 max-w-7xl mx-auto">
      {/* 1. Pauseable Live Climate Advisory Ticker */}
      <ClimateAdvisoryTicker setActiveTab={setActiveTab} />

      {/* 2. Institutional Executive Banner (#0f2942 Deep Navy) */}
      <section className="gigw-dark rounded-2xl overflow-hidden bg-[#0f2942] border border-[#1e3a5f] shadow-md p-6 sm:p-10 text-white">
        <div className="max-w-4xl space-y-4">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/20 text-amber-300 text-[11px] font-bold uppercase tracking-wider">
            <Globe2 className="w-3.5 h-3.5" />
            <span>Chhattisgarh 33-District Climate Command &amp; Decision Support</span>
          </div>

          <h1 className="text-2xl sm:text-4xl font-extrabold text-white tracking-tight leading-tight">
            ClimateTwin AI — Multi-Sector Climate Intelligence Portal
          </h1>

          <p className="text-sm text-slate-200 leading-relaxed max-w-3xl">
            Unified spatial decision-support prototype integrating live Open-Meteo observations, ST-GNN+LSTM probabilistic forecasts (P10–P50–P90), EnKF twin state assimilation, industrial–agricultural nexus stress, and highway corridor disruption screening across all 33 districts of Chhattisgarh.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <button
              onClick={() => setActiveTab('dashboard')}
              className="px-5 py-2.5 rounded-lg bg-[#f97316] hover:bg-[#ea580c] text-white font-bold text-xs sm:text-sm transition-colors flex items-center gap-2 cursor-pointer shadow-sm"
            >
              <span>Open Live State Dashboard</span>
              <ArrowRight className="w-4 h-4" />
            </button>

            <button
              onClick={() => setActiveTab('climate-map-3d')}
              className="px-5 py-2.5 rounded-lg bg-white/10 hover:bg-white/20 text-white font-bold text-xs sm:text-sm border border-white/25 transition-colors flex items-center gap-2 cursor-pointer"
            >
              <MapPin className="w-4 h-4 text-emerald-300" />
              <span>Launch 3D Climate Twin</span>
            </button>
          </div>
        </div>
      </section>

      {/* 3. Executive KPI Ribbon (4 Left-Border Color-Coded Cards) */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl p-4 border border-[#d5dfec] border-l-4 border-l-[#0f2942] shadow-sm space-y-1">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Districts Monitored
          </div>
          <div className="text-2xl font-black text-[#0f2942] font-mono metric-num">33 / 33</div>
          <div className="text-xs text-slate-600 flex items-center gap-1">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#047857]" />
            Full state spatial boundary coverage
          </div>
        </div>

        <div className="bg-white rounded-xl p-4 border border-[#d5dfec] border-l-4 border-l-[#b91c1c] shadow-sm space-y-1">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            High / Critical Risk Districts
          </div>
          <div className="text-2xl font-black text-[#b91c1c] font-mono metric-num">
            {kpiStats.highRiskCount}
          </div>
          <div className="text-xs text-slate-600">
            Dynamic H-E-V-CC &amp; 3-Hazard Engine
          </div>
        </div>

        <div className="bg-white rounded-xl p-4 border border-[#d5dfec] border-l-4 border-l-[#047857] shadow-sm space-y-1">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            CQR Probabilistic Coverage
          </div>
          <div className="text-2xl font-black text-[#047857] font-mono metric-num">
            {kpiStats.cqrCoveragePct}
          </div>
          <div className="text-xs text-slate-600">
            Empirical 80% target interval (Test n=104,544)
          </div>
        </div>

        <div className="bg-white rounded-xl p-4 border border-[#d5dfec] border-l-4 border-l-[#b45309] shadow-sm space-y-1">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Data Provenance &amp; Missingness
          </div>
          <div className="text-2xl font-black text-[#0f2942] font-mono metric-num">
            Grade {kpiStats.reliabilityGrade} <span className="text-sm font-normal text-slate-500">({kpiStats.missingPct} miss)</span>
          </div>
          <div className="text-xs text-slate-600 flex items-center gap-1">
            <Database className="w-3.5 h-3.5 text-[#b45309]" />
            Open-Meteo + ERA5-Land + DEM
          </div>
        </div>
      </section>

      {/* 4. Departmental Officer Quick-Access Cells */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-lg font-extrabold text-[#0f2942] tracking-tight">
              Departmental Decision-Support Modules
            </h2>
            <p className="text-xs text-slate-600">
              Select a specialized operational view tailored for state disaster, industrial, agriculture, and transport departments.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[
            {
              dept: 'Disaster Management & Weather Cell',
              title: 'AI Uncertainty Forecasts & 3D GIS Twin',
              desc: 'Inspect 1–7 day ST-GNN+LSTM P10–P50–P90 prediction intervals, >15/35/64.5 mm heavy-rain probabilities, and 9-layer 3D terrain maps.',
              accent: 'border-t-4 border-t-[#0f2942]',
              Icon: BrainCircuit,
              primaryTab: 'ai-prediction',
              primaryLabel: 'Open AI Uncertainty',
              secondaryTab: 'climate-map-3d',
              secondaryLabel: '3D Terrain Map',
            },
            {
              dept: 'Industry & Environment Department',
              title: 'Industrial Mitigation Sandbox (Korba/Raigarh/Bhilai/Raipur)',
              desc: 'Test counterfactual emission abatement, green-belt buffers, and peak solar load shifting with transparent before-vs-after UHI & stress indices.',
              accent: 'border-t-4 border-t-[#047857]',
              Icon: Factory,
              primaryTab: 'scenario-simulation',
              primaryLabel: 'Launch Mitigation Sandbox',
              secondaryTab: 'nexus',
              secondaryLabel: 'Industrial Registry',
            },
            {
              dept: 'District Vulnerability & Agriculture Cell',
              title: 'Dynamic Vulnerability Matrix & Climate Trends',
              desc: 'Configure H/E/V/CC weights, inspect compound hazard triggers (Heat+AQI, Waterlogging, Ag Deficit), Mann–Kendall trends, and ETCCDI extremes.',
              accent: 'border-t-4 border-t-[#b45309]',
              Icon: Sprout,
              primaryTab: 'climate-risk',
              primaryLabel: 'Dynamic Vulnerability',
              secondaryTab: 'climate-history',
              secondaryLabel: 'Trends & ETCCDI',
            },
            {
              dept: 'Transport & Freight Logistics Cell',
              title: 'Highway Corridor Disruption & Safe Windows',
              desc: 'Evaluate Raipur–Bilaspur–Korba, Raipur–Durg–Rajnandgaon, and NH-30 Jagdalpur corridors for rain, heat, smog/fog proxy & safe departure slots.',
              accent: 'border-t-4 border-t-[#b91c1c]',
              Icon: Truck,
              primaryTab: 'logistics',
              primaryLabel: 'Corridor Risk Layer',
              secondaryTab: 'research-analytics',
              secondaryLabel: 'Research Evidence & Replay',
            },
          ].map((card) => {
            const Icon = card.Icon;
            return (
              <div
                key={card.dept}
                className={`bg-white rounded-xl p-5 border border-[#d5dfec] ${card.accent} shadow-sm flex flex-col justify-between gap-4 hover:shadow-md transition-shadow`}
              >
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                      {card.dept}
                    </span>
                    <div className="p-2 rounded-lg bg-slate-100 text-[#0f2942] border border-slate-200">
                      <Icon className="w-4 h-4" />
                    </div>
                  </div>
                  <h3 className="text-base font-bold text-[#0f2942]">{card.title}</h3>
                  <p className="text-xs text-slate-600 leading-relaxed">{card.desc}</p>
                </div>

                <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-200">
                  <button
                    type="button"
                    onClick={() => setActiveTab(card.primaryTab)}
                    className="gigw-dark px-3.5 py-1.5 rounded-lg bg-[#0f2942] hover:bg-[#1e3a5f] text-white text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer transition-colors"
                  >
                    <span>{card.primaryLabel}</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveTab(card.secondaryTab)}
                    className="px-3.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-[#0f2942] border border-slate-300 text-xs font-semibold cursor-pointer transition-colors"
                  >
                    {card.secondaryLabel}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Mandatory Research Prototype Notice */}
      <div className="p-3.5 rounded-xl bg-white border border-[#d5dfec] border-l-4 border-l-[#0f2942] text-xs text-slate-700 flex items-start gap-2.5">
        <Info className="w-4 h-4 text-[#0f2942] shrink-0 mt-0.5" />
        <div>
          <strong className="text-[#0f2942]">Institutional Notice:</strong> Chhattisgarh Climate Intelligence &amp; Decision-Support Prototype (Research Initiative — Not an Official Government Portal). All scenario simulations and historical benchmarks carry explicit provenance and limitation tags.
        </div>
      </div>
    </div>
  );
};

export default HomePage;
