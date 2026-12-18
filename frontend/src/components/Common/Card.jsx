import React from 'react';

export const Card = ({ children, className = '', title, subtitle, icon: Icon, badge, action }) => {
  return (
    <div className={`bg-slate-900/90 backdrop-blur-sm rounded-2xl p-5 sm:p-6 border border-slate-800/90 shadow-lg shadow-slate-950/50 transition-colors hover:border-slate-700/90 ${className}`}>
      {(title || Icon || badge || action) && (
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4 pb-3 border-b border-slate-800/80">
          <div className="flex items-center gap-2.5 min-w-0">
            {Icon && (
              <div className="p-2 rounded-xl bg-cyan-500/10 border border-cyan-500/20 text-cyan-400 shrink-0">
                <Icon className="w-4 h-4" />
              </div>
            )}
            <div className="min-w-0">
              {title && (
                <h3 className="text-xs sm:text-sm font-bold text-slate-100 uppercase tracking-wider truncate">
                  {title}
                </h3>
              )}
              {subtitle && (
                <p className="text-[11px] text-slate-400 truncate mt-0.5">{subtitle}</p>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {badge && (
              <span className="text-[11px] font-semibold font-mono px-2.5 py-0.5 rounded-full bg-slate-800/90 text-cyan-300 border border-slate-700/80">
                {badge}
              </span>
            )}
            {action}
          </div>
        </div>
      )}
      {children}
    </div>
  );
};

export default Card;
