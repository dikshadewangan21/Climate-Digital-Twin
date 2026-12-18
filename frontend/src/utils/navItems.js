import {
  Home,
  LayoutDashboard,
  Compass,
  History,
  BrainCircuit,
  CalendarDays,
  Sliders,
  PlaneTakeoff,
  Columns2,
  Info,
  Activity,
  ShieldAlert,
  BarChart3,
  Factory,
  Globe2,
  Truck,
} from 'lucide-react';

export const NAV_GROUPS = [
  {
    id: 'overview',
    title: 'Overview & Maps',
    items: [
      { id: 'home', label: 'Home', icon: Home, description: 'Overview & Highlights' },
      { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard, description: 'Live Weather Overview' },
      { id: 'climate-map-3d', label: '3D Climate Twin', icon: Globe2, description: 'WebGL 3D Terrain & 9 Layers' },
      { id: 'district-explorer', label: 'District Explorer', icon: Compass, description: '33 Districts Directory' },
    ],
  },
  {
    id: 'forecasting',
    title: 'Forecasting & Risk',
    items: [
      { id: 'ai-prediction', label: 'AI Forecast (CQR)', icon: BrainCircuit, description: 'Probabilistic P10/P50/P90 Outlook' },
      { id: '14-day-weather', label: '14-Day Weather', icon: CalendarDays, description: 'Past 7 + Today + Next 7' },
      { id: 'climate-risk', label: 'Risk & Vulnerability', icon: ShieldAlert, description: 'IMD Heatwave, Drought & H-E-V-CC' },
    ],
  },
  {
    id: 'digital-twin',
    title: 'Digital Twin & Impact',
    items: [
      { id: 'digital-twin', label: 'Digital Twin (EnKF)', icon: Activity, description: 'State Assimilation & Sync' },
      { id: 'scenario-simulation', label: 'Mitigation Sandbox', icon: Sliders, description: 'What-If & Industrial Simulation' },
      { id: 'nexus', label: 'Chhattisgarh Nexus', icon: Factory, description: 'Coal, Steel, Paddy & Water Stress' },
      { id: 'logistics', label: 'Mobility & Logistics', icon: Truck, description: 'Corridor Risk & Safe Travel Windows' },
      { id: 'travel-assistant', label: 'Travel Assistant', icon: PlaneTakeoff, description: 'Trip Weather Advisory' },
    ],
  },
  {
    id: 'research',
    title: 'Research & Evidence',
    items: [
      { id: 'climate-history', label: 'History & Trends', icon: History, description: 'Mann–Kendall, SPI & ETCCDI' },
      { id: 'research-analytics', label: 'Research Analytics', icon: BarChart3, description: 'Benchmarks, Replay, Drift & Export' },
      { id: 'compare-districts', label: 'Compare Districts', icon: Columns2, description: 'Cross-District Comparison' },
      { id: 'about', label: 'About & Sources', icon: Info, description: 'Methodology & Data Provenance' },
    ],
  },
];

export const NAV_ITEMS = NAV_GROUPS.flatMap((g) =>
  g.items.map((item) => ({ ...item, group: g.title }))
);
