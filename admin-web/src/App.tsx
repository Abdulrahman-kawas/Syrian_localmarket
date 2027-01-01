import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Route, Routes } from 'react-router';
import { hasSession, onSessionEnd, signOut } from './api/client';
import { AuditPage } from './pages/Audit';
import { CarriersPage } from './pages/Carriers';
import { ChecksPage } from './pages/Checks';
import { InvoicesPage } from './pages/Invoices';
import { JobsPage } from './pages/Jobs';
import { ListingsPage } from './pages/Listings';
import { LoginPage } from './pages/Login';
import { MarketPage } from './pages/Market';
import { NamesPage } from './pages/Names';
import { OverviewPage } from './pages/Overview';
import { ProviderPage, ProvidersPage } from './pages/Providers';
import { ReportsPage } from './pages/Reports';
import { SearchPage } from './pages/Search';
import { TracePage } from './pages/Trace';
import { UserPage, UsersPage } from './pages/Users';
import { Shell } from './ui/Shell';
import { useI18n } from './i18n';

export function App() {
  const { t } = useI18n();
  const queries = useQueryClient();
  const [signedIn, setSignedIn] = useState(hasSession);
  useEffect(() => {
    onSessionEnd(() => {
      queries.clear();
      setSignedIn(false);
    });
  }, [queries]);
  if (!signedIn) return <LoginPage onSignedIn={() => setSignedIn(true)} />;
  const leave = () => {
    queries.clear();
    setSignedIn(false);
    void signOut();
  };
  return (
    <Shell onSignOut={leave}>
      <Routes>
        <Route index element={<OverviewPage />} />
        <Route path="search" element={<SearchPage />} />
        <Route path="trace/:by/:id" element={<TracePage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="checks" element={<ChecksPage />} />
        <Route path="names" element={<NamesPage />} />
        <Route path="market" element={<MarketPage />} />
        <Route path="offers" element={<ListingsPage />} />
        <Route path="invoices" element={<InvoicesPage />} />
        <Route path="carriers" element={<CarriersPage />} />
        <Route path="providers" element={<ProvidersPage />} />
        <Route path="providers/:id" element={<ProviderPage />} />
        <Route path="people" element={<UsersPage />} />
        <Route path="people/:id" element={<UserPage />} />
        <Route path="jobs" element={<JobsPage />} />
        <Route path="log" element={<AuditPage />} />
        <Route path="*" element={<p>{t('error.NOT_FOUND')}</p>} />
      </Routes>
    </Shell>
  );
}
