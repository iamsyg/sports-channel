import { useState, type FormEvent } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { ApiError } from '../lib/apiClient';
import { loginUser } from '../lib/authApi';
import { useAuth } from '../lib/authContext';

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

interface FieldErrors {
  email?: string;
  password?: string;
}

function validateLoginFields(email: string, password: string): FieldErrors {
  const errors: FieldErrors = {};

  const trimmedEmail = email.trim();
  if (!trimmedEmail) {
    errors.email = 'Email is required.';
  } else if (!EMAIL_PATTERN.test(trimmedEmail)) {
    errors.email = 'Enter a valid email address.';
  }

  if (!password) {
    errors.password = 'Password is required.';
  }

  return errors;
}

function formatApiError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return 'Unable to sign in right now. Please try again.';
}

export function LoginPage() {
  const { setAuth, clearAuth, user, isAuthenticated } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});

  const loginMutation = useMutation({
    mutationFn: loginUser,
    onSuccess: (response) => {
      setAuth(response);
      setPassword('');
    },
  });

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const errors = validateLoginFields(email, password);
    setFieldErrors(errors);

    if (Object.keys(errors).length > 0) {
      return;
    }

    loginMutation.mutate({
      email: email.trim(),
      password,
    });
  };

  if (isAuthenticated && user) {
    return (
      <section className="mx-auto max-w-md rounded-xl border border-emerald-900/70 bg-slate-900/60 p-6">
        <div className="flex items-center gap-2 text-emerald-300">
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" aria-hidden="true" />
          <p className="text-xs font-medium uppercase tracking-wider">Signed in</p>
        </div>
        <h1 className="mt-2 text-xl font-semibold tracking-tight text-slate-50">{user.name}</h1>
        <p className="mt-1 text-sm text-slate-300">
          {user.email} · <span className="font-medium text-slate-100">{user.role}</span>
        </p>
        <div className="mt-5 flex flex-wrap gap-3">
          <Link
            to="/matches"
            className="inline-flex items-center rounded-md bg-emerald-500 px-4 py-2 text-sm font-medium text-slate-950 transition-colors hover:bg-emerald-400"
          >
            Browse matches
          </Link>
          <button
            type="button"
            onClick={() => {
              clearAuth();
              loginMutation.reset();
            }}
            className="inline-flex items-center rounded-md border border-slate-700 px-4 py-2 text-sm font-medium text-slate-200 transition-colors hover:bg-slate-800"
          >
            Sign out
          </button>
        </div>
      </section>
    );
  }

  return (
    <section className="mx-auto max-w-md rounded-xl border border-slate-800 bg-slate-900/60 p-6">
      <h1 className="text-xl font-semibold tracking-tight text-slate-50">Sign in</h1>
      <p className="mt-1.5 text-sm text-slate-300">
        Access your predictions, leaderboard rank, and fan chat.
      </p>

      {loginMutation.isError ? (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-rose-900/70 bg-rose-950/30 px-3 py-2.5 text-sm text-rose-200"
        >
          {formatApiError(loginMutation.error)}
        </div>
      ) : null}

      <form onSubmit={handleSubmit} noValidate className="mt-5 space-y-4">
        <div>
          <label htmlFor="login-email" className="block text-sm font-medium text-slate-200">
            Email
          </label>
          <input
            id="login-email"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => {
              setEmail(event.target.value);
              if (fieldErrors.email) {
                setFieldErrors((prev) => ({ ...prev, email: undefined }));
              }
            }}
            aria-invalid={Boolean(fieldErrors.email)}
            aria-describedby={fieldErrors.email ? 'login-email-error' : undefined}
            placeholder="you@example.com"
            className="mt-1.5 block w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
          />
          {fieldErrors.email ? (
            <p id="login-email-error" className="mt-1 text-xs text-rose-300">
              {fieldErrors.email}
            </p>
          ) : null}
        </div>

        <div>
          <label htmlFor="login-password" className="block text-sm font-medium text-slate-200">
            Password
          </label>
          <input
            id="login-password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => {
              setPassword(event.target.value);
              if (fieldErrors.password) {
                setFieldErrors((prev) => ({ ...prev, password: undefined }));
              }
            }}
            aria-invalid={Boolean(fieldErrors.password)}
            aria-describedby={fieldErrors.password ? 'login-password-error' : undefined}
            placeholder="Enter your password"
            className="mt-1.5 block w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
          />
          {fieldErrors.password ? (
            <p id="login-password-error" className="mt-1 text-xs text-rose-300">
              {fieldErrors.password}
            </p>
          ) : null}
        </div>

        <button
          type="submit"
          disabled={loginMutation.isPending}
          className="w-full rounded-lg bg-emerald-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition-colors hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loginMutation.isPending ? 'Signing in…' : 'Sign in'}
        </button>
      </form>

      <p className="mt-5 text-center text-xs text-slate-400">
        New to Krikbuzz Live?{' '}
        <Link to="/signup" className="font-medium text-emerald-400 hover:text-emerald-300">
          Create a fan account
        </Link>
      </p>
    </section>
  );
}
