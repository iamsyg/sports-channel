import { createBrowserRouter } from 'react-router-dom';
import { AppShell } from './components/AppShell';
import { ServiceStatusIndicator } from './components/ServiceStatusIndicator';
import { AdminPage } from './pages/AdminPage';
import { LoginPage } from './pages/LoginPage';
import { NotFoundPage } from './pages/NotFoundPage';
import { PlaceholderPage } from './pages/PlaceholderPage';
import { SignupPage } from './pages/SignupPage';

export const router = createBrowserRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      {
        index: true,
        element: (
          <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
            <h1 className="text-xl font-semibold tracking-tight text-slate-50">Krikbuzz Live</h1>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-300">
              Foundation shell is ready. Live matches, ball-by-ball commentary, predictions, and fan
              chat will be implemented incrementally.
            </p>
            <ServiceStatusIndicator />
          </section>
        ),
      },
      {
        path: 'matches',
        element: (
          <PlaceholderPage
            title="Matches"
            description="Placeholder route for upcoming, live, and completed cricket matches."
          />
        ),
      },
      {
        path: 'leaderboard',
        element: (
          <PlaceholderPage
            title="Leaderboard"
            description="Placeholder route for prediction rankings and user scores."
          />
        ),
      },
      {
        path: 'admin',
        element: <AdminPage />,
      },
      {
        path: 'signup',
        element: <SignupPage />,
      },
      {
        path: 'login',
        element: <LoginPage />,
      },
      {
        path: '*',
        element: <NotFoundPage />,
      },
    ],
  },
]);
