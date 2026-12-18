import React, { useState } from 'react';
import {
  LogIn,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  CloudSun,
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
          className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-40 lg:hidden"
        />
      )}

      <aside
        className={`fixed top-0 bottom-0 left-0 z-50 flex flex-col bg-slate-950/95 backdrop-blur-xl border-r border-slate-800/80 transition-all duration-300 ease-in-out ${
          sidebarCollapsed ? 'w-20' : 'w-64'
        } ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        {/* Brand Header */}
        <div className="h-16 flex items-center justify-between px-4 border-b border-slate-800/80 shrink-0">
          <div
            onClick={() => handleNav('home')}
            className="flex items-center gap-3 cursor-pointer overflow-hidden group"
          >
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-500/20 to-blue-600/20 border border-cyan-500/35 flex items-center justify-center text-cyan-400 group-hover:scale-105 transition-transform shrink-0 shadow-inner shadow-cyan-500/10">
              <CloudSun className="w-5 h-5 text-cyan-400" />
            </div>
            {!sidebarCollapsed && (
              <div className="flex flex-col min-w-0">
                <span className="font-extrabold text-sm tracking-tight text-white flex items-center gap-1.5 font-heading">
                  ClimateTwin <span className="text-cyan-400 font-mono text-xs">AI</span>
                </span>
                <span className="text-[10px] text-slate-400 font-medium truncate">
                  Chhattisgarh 33-District Twin
                </span>
              </div>
            )}
          </div>

          <button
            onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
            className="hidden lg:flex w-7 h-7 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-800 items-center justify-center text-slate-400 hover:text-white transition-colors cursor-pointer"
            title={sidebarCollapsed ? 'Expand Sidebar' : 'Collapse Sidebar'}
          >
            {sidebarCollapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        {/* Grouped Navigation List */}
        <nav className="flex-1 overflow-y-auto px-2.5 py-3.5 space-y-4">
          {NAV_GROUPS.map((group) => {
            const groupHasActive = group.items.some((it) => it.id === activeTab);
            const isGroupCollapsed = Boolean(collapsedGroups[group.id]) && !groupHasActive;

            return (
              <div key={group.id} className="space-y-1">
                {!sidebarCollapsed ? (
                  <button
                    type="button"
                    onClick={() => toggleGroup(group.id)}
                    className="w-full flex items-center justify-between px-2.5 py-1 text-[10px] font-bold uppercase tracking-widest text-slate-500 hover:text-slate-300 transition-colors cursor-pointer"
                  >
                    <span>{group.title}</span>
                    {isGroupCollapsed ? (
                      <ChevronRight className="w-3 h-3" />
                    ) : (
                      <ChevronDown className="w-3 h-3" />
                    )}
                  </button>
                ) : (
                  <div className="mx-2 my-1 border-t border-slate-800/70" />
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
                          className={`w-full flex items-center gap-3 px-3 py-2 rounded-xl text-left transition-all duration-150 cursor-pointer group relative ${
                            isActive
                              ? 'bg-gradient-to-r from-cyan-500/15 via-blue-500/10 to-transparent text-cyan-200 font-semibold border border-cyan-500/35 shadow-sm'
                              : 'text-slate-400 hover:text-slate-100 hover:bg-slate-900/80 border border-transparent'
                          }`}
                        >
                          {isActive && (
                            <span className="absolute left-0 top-1.5 bottom-1.5 w-0.5 rounded-r-full bg-cyan-400" />
                          )}
                          <Icon
                            className={`w-4 h-4 shrink-0 transition-colors ${
                              isActive ? 'text-cyan-400' : 'text-slate-500 group-hover:text-cyan-300'
                            }`}
                          />
                          {!sidebarCollapsed && (
                            <span className="text-xs tracking-wide truncate">{item.label}</span>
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

        {/* Bottom User & System Status Card */}
        <div className="p-3 border-t border-slate-800/80 bg-slate-950/70 shrink-0 space-y-2">
          <button
            onClick={() => handleNav('login')}
            className={`w-full flex items-center gap-3 px-3 py-2 rounded-xl text-xs transition-colors cursor-pointer ${
              activeTab === 'login'
                ? 'bg-cyan-500/20 text-cyan-200 border border-cyan-500/35'
                : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900 border border-slate-800/80'
            }`}
          >
            <LogIn className="w-4 h-4 text-cyan-400 shrink-0" />
            {!sidebarCollapsed && (
              <div className="flex items-center justify-between w-full min-w-0">
                <span className="truncate font-medium">{user ? user.name || 'Account' : 'Sign In / Account'}</span>
                <span
                  className={`text-[10px] px-1.5 py-0.5 rounded font-mono ${
                    user
                      ? 'bg-emerald-950 border border-emerald-500/30 text-emerald-300'
                      : 'bg-slate-900 border border-slate-700 text-slate-300'
                  }`}
                >
                  {user ? 'Active' : 'Guest'}
                </span>
              </div>
            )}
          </button>

          {!sidebarCollapsed && (
            <div className="px-3 py-2 rounded-xl bg-slate-900/90 border border-slate-800/80 flex items-center justify-between text-[11px]">
              <div className="flex items-center gap-2">
                <span
                  className={`w-2 h-2 rounded-full ${
                    backendStatus ? 'bg-emerald-400 shadow-[0_0_8px_#34d399]' : 'bg-rose-500'
                  }`}
                />
                <span className="text-slate-400">API Gateway</span>
              </div>
              <span className={`font-mono font-bold ${backendStatus ? 'text-emerald-400' : 'text-rose-400'}`}>
                {backendStatus ? 'ONLINE' : 'OFFLINE'}
              </span>
            </div>
          )}
        </div>
      </aside>
    </>
  );
};

export default Sidebar;
