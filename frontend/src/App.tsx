import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { WifiOff } from 'lucide-react';
import { useMemo, useState } from 'react';
import { API_BASE_URL, NetworkOfflineError, apiClient, type AuthContext } from './api/client';
import { DEFAULT_PERSONAS } from './api/mockData';
import type { Persona } from './api/types';
import { TopBar, type TabKey } from './components/TopBar';
import { AssistantView } from './views/AssistantView';
import { ManagerDashboardView } from './views/ManagerDashboardView';
import { SchemeAdminView } from './views/SchemeAdminView';
import { VisitPlanView } from './views/VisitPlanView';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      refetchOnWindowFocus: false,
    },
  },
});

function Workspace() {
  const [activeTab, setActiveTab] = useState<TabKey>('visit-plan');
  const [activeUserId, setActiveUserId] = useState<string>('REP_101');
  const [mockMode, setMockMode] = useState<boolean>(false);

  const healthQuery = useQuery({
    queryKey: ['health', mockMode],
    queryFn: () => apiClient.getHealth(mockMode),
    refetchInterval: mockMode ? false : 15_000,
    retry: false,
  });

  const isOffline = !mockMode && healthQuery.error instanceof NetworkOfflineError;

  const personasQuery = useQuery({
    queryKey: ['personas', mockMode],
    queryFn: () => apiClient.getPersonas(mockMode),
    retry: false,
  });

  const personas: Persona[] = useMemo(() => {
    const fetched = personasQuery.data?.personas;
    if (fetched && fetched.length > 0) return fetched;
    return DEFAULT_PERSONAS;
  }, [personasQuery.data]);

  const activePersona: Persona = useMemo(() => {
    return personas.find((p) => p.user_id === activeUserId) ?? personas[0];
  }, [personas, activeUserId]);

  const auth: AuthContext = useMemo(
    () => ({
      userId: activePersona.user_id,
      role: activePersona.role,
      mockMode,
    }),
    [activePersona.user_id, activePersona.role, mockMode]
  );

  const handleSwitchPersona = (persona: Persona) => {
    setActiveUserId(persona.user_id);
  };

  return (
    <div className="min-h-screen bg-[#F5F5F7] text-[#1D1D1F]">
      <TopBar
        activeTab={activeTab}
        onTabChange={setActiveTab}
        personas={personas}
        activePersona={activePersona}
        onPersonaChange={setActiveUserId}
        health={healthQuery.data}
        isOffline={isOffline}
        mockMode={mockMode}
        onToggleMockMode={() => setMockMode((prev) => !prev)}
      />

      {/* Offline / Mock Fallback Banner */}
      {(isOffline || mockMode) && (
        <div className="border-b border-amber-200/80 bg-amber-50/90 px-4 py-2.5">
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2 text-xs text-amber-950">
            <div className="flex items-center gap-2">
              <WifiOff className="h-4 w-4 shrink-0 text-amber-700" />
              {mockMode ? (
                <span>
                  <strong>Mock Fallback Mode active:</strong> Simulating API responses locally.
                  Switch back anytime to connect to{' '}
                  <code className="font-mono">{API_BASE_URL}</code>.
                </span>
              ) : (
                <span>
                  <strong>Backend offline</strong> at{' '}
                  <code className="font-mono">{API_BASE_URL}</code>. Start the FastAPI server or
                  enable Mock Fallback to preview all 4 workflows standalone.
                </span>
              )}
            </div>
            <button
              type="button"
              onClick={() => {
                setMockMode((prev) => !prev);
                queryClient.invalidateQueries();
              }}
              className="rounded-full bg-amber-900 px-3.5 py-1 text-[11px] font-semibold text-white transition-colors hover:bg-amber-800"
            >
              {mockMode ? 'Reconnect Live Backend' : 'Enable Mock Fallback'}
            </button>
          </div>
        </div>
      )}

      {/* Main Content Canvas */}
      <main className="mx-auto max-w-[1440px] px-4 py-6 sm:px-6">
        {activeTab === 'visit-plan' && (
          <VisitPlanView
            auth={auth}
            personas={personas}
            onSwitchPersona={handleSwitchPersona}
          />
        )}
        {activeTab === 'assistant' && (
          <AssistantView auth={auth} activePersona={activePersona} />
        )}
        {activeTab === 'manager' && (
          <ManagerDashboardView
            auth={auth}
            personas={personas}
            onSwitchPersona={handleSwitchPersona}
          />
        )}
        {activeTab === 'admin' && (
          <SchemeAdminView
            auth={auth}
            personas={personas}
            onSwitchPersona={handleSwitchPersona}
          />
        )}
      </main>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <Workspace />
    </QueryClientProvider>
  );
}
