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
  ClipboardCheck,
} from 'lucide-react';

export const NAV_GROUPS = [
  {
    id: 'overview',
    title: 'Overview & Maps',
    items: [
      { id: 'home', label: 'Home', icon: Home, description: 'Overview & Quick Access' },
      { id: 'decision-support', label: 'Action Brief (CDSS)', icon: ClipboardCheck, description: '7-Question Risk & Action Playbook', highlight: true },
      { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard, description: 'Live District Weather' },
      { id: 'scenario-simulation', label: 'What-If Simulator', icon: Sliders, description: 'Test Rain, Heat & Industry Impact', highlight: true },
      { id: 'climate-map-3d', label: '3D Climate Twin', icon: Globe2, description: 'Interactive 33-District 3D Map' },
      { id: 'district-explorer', label: 'District Explorer', icon: Compass, description: 'All 33 Districts Directory' },
    ],
  },
  {
    id: 'forecasting',
    title: 'Forecasting & Risk',
    items: [
      { id: 'ai-prediction', label: 'Weather Forecast', icon: BrainCircuit, description: '7-Day Expected, Low & High Ranges' },
      { id: '14-day-weather', label: '14-Day Weather', icon: CalendarDays, description: 'Past 7 + Today + Next 7' },
      { id: 'climate-risk', label: 'District Risk & Alerts', icon: ShieldAlert, description: 'Heatwave, Drought & Flood Risk' },
    ],
  },
  {
    id: 'digital-twin',
    title: 'Live Sync & Sectors',
    items: [
      { id: 'digital-twin', label: 'Live Data Sync', icon: Activity, description: '33-District Sync & Accuracy Check' },
      { id: 'nexus', label: 'Industry, Agri & Water', icon: Factory, description: 'Coal, Steel, Paddy & Water Stress' },
      { id: 'logistics', label: 'Mobility & Logistics', icon: Truck, description: 'Highway Risk & Safe Travel Times' },
      { id: 'travel-assistant', label: 'Travel Assistant', icon: PlaneTakeoff, description: 'Trip Weather Advisory' },
    ],
  },
  {
    id: 'research',
    title: 'Trends & Research',
    items: [
      { id: 'climate-history', label: '10-Year Trends', icon: History, description: 'Temperature, Drought & Rain History' },
      { id: 'research-analytics', label: 'Research Analytics', icon: BarChart3, description: 'Technical Benchmarks, Replay & Export' },
      { id: 'compare-districts', label: 'Compare Districts', icon: Columns2, description: 'Side-by-Side Comparison' },
      { id: 'about', label: 'About & Sources', icon: Info, description: 'Data Sources & Disclaimers' },
    ],
  },
];

export const NAV_ITEMS = NAV_GROUPS.flatMap((g) =>
  g.items.map((item) => ({ ...item, group: g.title }))
);
