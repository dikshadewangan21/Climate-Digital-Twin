import React, { useState } from 'react';
import {
  LogIn,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  Shield,
} from 'lucide-react';
import { NAV_GROUPS } from '../../utils/navItems';

export const Sidebar = ({
  activeTab,
  setActiveTab,
  sidebarCollapsed,
  setSidebarCollapsed,
  mobileOpen,
  setMobileOpen,
  backendStatus,
  user,
  setUser: _setUser,
}) => {
  const [collapsedGroups, setCollapsedGroups] = useState({});

  const handleNav = (tabId) => {
    setActiveTab(tabId);
    if (setMobileOpen) setMobileOpen(false);
  };

  const toggleGroup = (gid) => {
    setCollapsedGroups((prev) => ({ ...prev, [gid]: !prev[gid] }));
  };

  return (
    <>
      {mobileOpen && (
        <div
          onClick={() => setMobileOpen(false)}
          className="fixed inset-0 bg-slate-900/50 backdrop-blur-sm z-40 lg:hidden"
        />
      )}

      <aside
        className={`fixed top-0 bottom-0 left-0 z-50 flex flex-col bg-white border-r border-[#d5dfec] shadow-sm transition-all duration-300 ease-in-out ${
          sidebarCollapsed ? 'w-20' : 'w-64'
        } ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        {/* Top Navy Portal Brand Bar */}
        <div className="gigw-dark h-16 flex items-center justify-between px-4 bg-[#0f2942] border-b border-[#1e3a5f] shrink-0">
          <div
            onClick={() => handleNav('home')}
            className="flex items-center gap-2.5 cursor-pointer overflow-hidden"
          >
            <div className="w-9 h-9 rounded-lg bg-white/10 border border-white/20 flex items-center justify-center text-amber-300 shrink-0">
              <Shield className="w-5 h-5" />
            </div>
            {!sidebarCollapsed && (
              <div className="flex flex-col min-w-0">
                <span className="font-extrabold text-sm tracking-tight text-white truncate">
                  ClimateTwin AI
                </span>
                <span className="text-[10px] text-slate-300 truncate">
                  Chhattisgarh Command
                </span>
              </div>
            )}
          </div>

          <button
            onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
            className="hidden lg:flex w-7 h-7 rounded-md bg-white/10 hover:bg-white/20 border border-white/15 items-center justify-center text-white transition-colors cursor-pointer"
            title={sidebarCollapsed ? 'Expand Sidebar' : 'Collapse Sidebar'}
          >
            {sidebarCollapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        {/* Grouped Collapsible Navigation List */}
        <nav className="flex-1 overflow-y-auto px-2.5 py-4 space-y-4 bg-slate-50/50">
          {NAV_GROUPS.map((group) => {
            const groupHasActive = group.items.some((it) => it.id === activeTab);
            const isGroupCollapsed = Boolean(collapsedGroups[group.id]) && !groupHasActive;

            return (
              <div key={group.id} className="space-y-1">
                {!sidebarCollapsed ? (
                  <button
                    type="button"
                    onClick={() => toggleGroup(group.id)}
                    className="w-full flex items-center justify-between px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-slate-500 hover:text-[#0f2942] transition-colors cursor-pointer"
                  >
                    <span>{group.title}</span>
                    {isGroupCollapsed ? (
                      <ChevronRight className="w-3 h-3" />
                    ) : (
                      <ChevronDown className="w-3 h-3" />
                    )}
                  </button>
                ) : (
                  <div className="mx-2 my-1 border-t border-slate-200" />
                )}

                {(!isGroupCollapsed || sidebarCollapsed) && (
                  <div className="space-y-0.5">
                    {group.items.map((item) => {
                      const Icon = item.icon;
                      const isActive = activeTab === item.id;
                      return (
                        <button
                          key={item.id}
                          onClick={() => handleNav(item.id)}
                          title={sidebarCollapsed ? `${group.title}: ${item.label}` : item.description}
                          className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-left transition-colors cursor-pointer group relative ${
                            isActive
                              ? 'gigw-dark bg-[#0f2942] text-white font-semibold shadow-sm'
                              : 'text-slate-700 hover:text-[#0f2942] hover:bg-slate-200/60'
                          }`}
                        >
                          {isActive && (
                            <span className="absolute left-0 top-1.5 bottom-1.5 w-1 rounded-r bg-[#f97316]" />
                          )}
                          <Icon
                            className={`w-4 h-4 shrink-0 transition-colors ${
                              isActive ? 'text-amber-300' : 'text-slate-500 group-hover:text-[#0f2942]'
                            }`}
                          />
                          {!sidebarCollapsed && (
                            <span className="text-xs tracking-wide truncate flex-1">{item.label}</span>
                          )}
                          {!sidebarCollapsed && item.highlight && !isActive && (
                            <span className="text-[9px] font-bold uppercase px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 border border-amber-300 shrink-0">
                              Try
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </nav>

        {/* Bottom Officer Access & System Status */}
        <div className="p-3 border-t border-[#d5dfec] bg-white shrink-0 space-y-2">
          <button
            onClick={() => handleNav('login')}
            className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-xs transition-colors cursor-pointer ${
              activeTab === 'login'
                ? 'gigw-dark bg-[#0f2942] text-white'
                : 'text-slate-700 hover:bg-slate-100 border border-slate-200'
            }`}
          >
            <LogIn className={`w-4 h-4 shrink-0 ${activeTab === 'login' ? 'text-amber-300' : 'text-[#0f2942]'}`} />
            {!sidebarCollapsed && (
              <div className="flex items-center justify-between w-full min-w-0">
                <span className="truncate font-semibold">{user ? (user.name || 'Officer Account') : 'Officer Access'}</span>
                <span
                  className={`text-[10px] px-1.5 py-0.5 rounded font-mono ${
                    user
                      ? 'bg-emerald-100 text-emerald-800 border border-emerald-300'
                      : 'bg-slate-100 text-slate-700 border border-slate-300'
                  }`}
                >
                  {user ? 'Signed In' : 'Open'}
                </span>
              </div>
            )}
          </button>

          {!sidebarCollapsed && (
            <div className="px-3 py-2 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between text-[11px]">
              <div className="flex items-center gap-2">
                <span className={`w-2 h-2 rounded-full ${backendStatus ? 'bg-emerald-600' : 'bg-rose-600'}`} />
                <span className="text-slate-600 font-medium">Data Gateway</span>
              </div>
              <span className={`font-mono font-bold ${backendStatus ? 'text-emerald-700' : 'text-rose-700'}`}>
                {backendStatus ? 'ACTIVE' : 'OFFLINE'}
              </span>
            </div>
          )}
        </div>
      </aside>
    </>
  );
};

export default Sidebar;
