import React from 'react';

export const Card = ({ children, className = '', title, subtitle, icon: Icon, badge, action }) => {
  return (
    <div className={`bg-white rounded-xl p-5 sm:p-6 border border-[#d5dfec] shadow-sm transition-colors hover:border-[#0f2942]/40 ${className}`}>
      {(title || Icon || badge || action) && (
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4 pb-3 border-b border-slate-200">
          <div className="flex items-center gap-2.5 min-w-0">
            {Icon && (
              <div className="p-2 rounded-lg bg-[#0f2942]/10 border border-[#0f2942]/15 text-[#0f2942] shrink-0">
                <Icon className="w-4 h-4" />
              </div>
            )}
            <div className="min-w-0">
              {title && (
                <h3 className="text-xs sm:text-sm font-bold text-[#0f2942] uppercase tracking-wider truncate">
                  {title}
                </h3>
              )}
              {subtitle && (
                <p className="text-[11px] text-slate-600 truncate mt-0.5">{subtitle}</p>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {badge && (
              <span className="text-[11px] font-semibold font-mono px-2.5 py-0.5 rounded-full bg-slate-100 text-[#0f2942] border border-slate-300">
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
