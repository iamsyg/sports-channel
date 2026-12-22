import { createBrowserRouter } from 'react-router-dom';
import { AppShell } from './components/AppShell';
import { NotFoundPage } from './pages/NotFoundPage';
import { PlaceholderPage } from './pages/PlaceholderPage';

export const router = createBrowserRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      {
        index: true,
        element: (
          <PlaceholderPage
            title="Krikbuzz Live"
            description="Foundation shell is ready. Live matches, ball-by-ball commentary, predictions, and fan chat will be implemented incrementally."
            note="Temporary backend connectivity check will be wired during Stage C (frontend-backend integration)."
          />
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
        path: 'login',
        element: (
          <PlaceholderPage
            title="Account"
            description="Placeholder route for authentication and user profile access."
          />
        ),
      },
      {
        path: '*',
        element: <NotFoundPage />,
      },
    ],
  },
]);
