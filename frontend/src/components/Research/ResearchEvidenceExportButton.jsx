import React, { useState } from 'react';
import { Download, FileCode2, FileSpreadsheet, FileText } from 'lucide-react';
import { downloadResearchExportBundle } from '../../services/api';

export const ResearchEvidenceExportButton = () => {
  const [downloading, setDownloading] = useState(null);
  const [errMsg, setErrMsg] = useState(null);

  const handleExport = async (fmt) => {
    setDownloading(fmt);
    setErrMsg(null);
    const res = await downloadResearchExportBundle(fmt);
    if (!res.success) {
      setErrMsg(res.error || 'Export failed');
    }
    setDownloading(null);
  };

  return (
    <div className="inline-flex flex-wrap items-center gap-2">
      <div className="inline-flex items-center gap-1.5 text-[11px] font-bold text-slate-300 mr-1">
        <Download className="w-3.5 h-3.5 text-cyan-400" />
        <span>Download Research Evidence Pack:</span>
      </div>
      {[
        { fmt: 'markdown', label: 'Markdown (.md)', Icon: FileText, cls: 'bg-cyan-500/20 border-cyan-500/40 text-cyan-200 hover:bg-cyan-500/30' },
        { fmt: 'csv', label: 'CSV (.csv)', Icon: FileSpreadsheet, cls: 'bg-emerald-500/20 border-emerald-500/40 text-emerald-200 hover:bg-emerald-500/30' },
        { fmt: 'json', label: 'JSON (.json)', Icon: FileCode2, cls: 'bg-indigo-500/20 border-indigo-500/40 text-indigo-200 hover:bg-indigo-500/30' },
      ].map(({ fmt, label, Icon, cls }) => (
        <button
          key={fmt}
          type="button"
          disabled={Boolean(downloading)}
          onClick={() => handleExport(fmt)}
          className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border text-xs font-semibold transition-colors cursor-pointer disabled:opacity-50 ${cls}`}
        >
          <Icon className="w-3.5 h-3.5" />
          <span>{downloading === fmt ? 'Generating...' : label}</span>
        </button>
      ))}
      {errMsg && <span className="text-[11px] text-rose-400">{errMsg}</span>}
    </div>
  );
};

export default ResearchEvidenceExportButton;
