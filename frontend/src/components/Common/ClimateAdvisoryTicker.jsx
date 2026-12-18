import React, { useEffect, useState } from 'react';
import { AlertTriangle, Pause, Play, Radio, ArrowRight } from 'lucide-react';
import { getAlerts, getDynamicVulnerability } from '../../services/api';

export const ClimateAdvisoryTicker = ({ setActiveTab }) => {
  const [items, setItems] = useState([]);
  const [paused, setPaused] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    async function loadAdvisories() {
      const [vulnRes, alertsRes] = await Promise.all([
        getDynamicVulnerability(),
        getAlerts(),
      ]);
      if (cancelled) return;

      const messages = [];
      if (vulnRes.success && Array.isArray(vulnRes.data?.districts)) {
        const highDistricts = vulnRes.data.districts
          .filter((d) => d.risk_tier === 'CRITICAL' || d.risk_tier === 'HIGH')
          .slice(0, 6);

        highDistricts.forEach((d) => {
          const flags = [];
          if (d.compound_hazards?.heat_aqi_stress?.flagged) flags.push('Heat+AQI');
          if (d.compound_hazards?.rain_soil_waterlogging?.flagged) flags.push('Waterlogging');
          if (d.compound_hazards?.deficit_heat_ag_stress?.flagged) flags.push('Ag Deficit');
          const flagText = flags.length ? flags.join(' & ') : d.explanation?.dominant_driver || 'Elevated Score';
          messages.push(
            `${d.district_name} [${d.risk_tier} ${d.risk_score}/100]: ${flagText} (Tmax ${d.indicators?.tmax_c ?? '--'}°C)`
          );
        });
      }

      if (alertsRes.success && Array.isArray(alertsRes.data?.alerts)) {
        alertsRes.data.alerts.slice(0, 4).forEach((al) => {
          if (al?.district && al?.message) {
            messages.push(`${al.district}: ${al.message}`);
          }
        });
      }

      if (messages.length === 0) {
        messages.push(
          '33 Chhattisgarh Districts Monitored: No active critical API warnings; screening live Open-Meteo & ERA5-Land baselines.'
        );
      }

      setItems(messages);
      setLoading(false);
    }

    loadAdvisories();
    return () => {
      cancelled = true;
    };
  }, []);

  const combinedText = items.join('   •   ');

  return (
    <div className="rounded-xl bg-white border border-[#d5dfec] border-l-4 border-l-[#b91c1c] shadow-sm overflow-hidden flex items-center justify-between gap-2 px-3 py-2 text-xs">
      <div className="flex items-center gap-2 shrink-0">
        <span className="gigw-dark inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-[#b91c1c] text-white text-[10px] font-bold uppercase tracking-wider">
          <Radio className="w-3 h-3" />
          Live Advisory
        </span>
      </div>

      <div className="flex-1 overflow-hidden relative h-5 flex items-center">
        {loading ? (
          <span className="text-slate-500 text-xs">Fetching active 33-district advisories...</span>
        ) : (
          <div className={`animate-gigw-ticker text-[#0f2942] font-medium ${paused ? 'paused' : ''}`}>
            <span className="pr-12">{combinedText}</span>
            <span className="pr-12" aria-hidden="true">{combinedText}</span>
          </div>
        )}
      </div>

      <div className="flex items-center gap-1.5 shrink-0">
        <button
          type="button"
          onClick={() => setPaused((p) => !p)}
          className="inline-flex items-center gap-1 px-2 py-1 rounded bg-slate-100 hover:bg-slate-200 text-[#0f2942] border border-slate-300 text-[11px] font-semibold cursor-pointer"
          title={paused ? 'Resume ticker' : 'Pause ticker'}
        >
          {paused ? <Play className="w-3 h-3" /> : <Pause className="w-3 h-3" />}
          <span className="hidden sm:inline">{paused ? 'Resume' : 'Pause'}</span>
        </button>

        {setActiveTab && (
          <button
            type="button"
            onClick={() => setActiveTab('climate-risk')}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#0f2942]/10 hover:bg-[#0f2942]/20 text-[#0f2942] border border-[#0f2942]/20 text-[11px] font-bold cursor-pointer"
          >
            <AlertTriangle className="w-3 h-3 text-[#b45309]" />
            <span className="hidden sm:inline">Risk Matrix</span>
            <ArrowRight className="w-3 h-3" />
          </button>
        )}
      </div>
    </div>
  );
};

export default ClimateAdvisoryTicker;
