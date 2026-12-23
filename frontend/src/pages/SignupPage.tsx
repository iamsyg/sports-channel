import { useState, type FormEvent } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { ApiError } from '../lib/apiClient';
import { signupUser } from '../lib/authApi';
import { useAuth } from '../lib/authContext';

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const MIN_PASSWORD_LENGTH = 8;

interface FieldErrors {
  name?: string;
  email?: string;
  password?: string;
}

function validateSignupFields(name: string, email: string, password: string): FieldErrors {
  const errors: FieldErrors = {};

  if (!name.trim()) {
    errors.name = 'Name is required.';
  }

  const trimmedEmail = email.trim();
  if (!trimmedEmail) {
    errors.email = 'Email is required.';
  } else if (!EMAIL_PATTERN.test(trimmedEmail)) {
    errors.email = 'Enter a valid email address.';
  }

  if (!password) {
    errors.password = 'Password is required.';
  } else if (password.length < MIN_PASSWORD_LENGTH) {
    errors.password = `Password must be at least ${MIN_PASSWORD_LENGTH} characters.`;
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
  return 'Something went wrong while creating your account. Please try again.';
}

export function SignupPage() {
  const { setAuth, user, isAuthenticated } = useAuth();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});

  const signupMutation = useMutation({
    mutationFn: signupUser,
    onSuccess: (response) => {
      setAuth(response);
      setPassword('');
    },
  });

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const errors = validateSignupFields(name, email, password);
    setFieldErrors(errors);

    if (Object.keys(errors).length > 0) {
      return;
    }

    signupMutation.mutate({
      name: name.trim(),
      email: email.trim(),
      password,
    });
  };

  if (signupMutation.isSuccess || (isAuthenticated && user)) {
    const activeUser = signupMutation.data?.user ?? user;
    return (
      <section className="mx-auto max-w-md rounded-xl border border-emerald-900/70 bg-slate-900/60 p-6">
        <div className="flex items-center gap-2 text-emerald-300">
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" aria-hidden="true" />
          <p className="text-xs font-medium uppercase tracking-wider">Account ready</p>
        </div>
        <h1 className="mt-2 text-xl font-semibold tracking-tight text-slate-50">
          Welcome, {activeUser?.name ?? 'Fan'}
        </h1>
        <p className="mt-2 text-sm text-slate-300">
          You are signed in as a{' '}
          <span className="font-medium text-slate-100">{activeUser?.role}</span>
          {activeUser?.email ? ` (${activeUser.email})` : ''}.
        </p>
        <div className="mt-5 flex flex-wrap gap-3">
          <Link
            to="/matches"
            className="inline-flex items-center rounded-md bg-emerald-500 px-4 py-2 text-sm font-medium text-slate-950 transition-colors hover:bg-emerald-400"
          >
            Browse matches
          </Link>
          <Link
            to="/"
            className="inline-flex items-center rounded-md border border-slate-700 px-4 py-2 text-sm font-medium text-slate-200 transition-colors hover:bg-slate-800"
          >
            Go home
          </Link>
        </div>
      </section>
    );
  }

  return (
    <section className="mx-auto max-w-md rounded-xl border border-slate-800 bg-slate-900/60 p-6">
      <h1 className="text-xl font-semibold tracking-tight text-slate-50">
        Create your fan account
      </h1>
      <p className="mt-1.5 text-sm text-slate-300">
        Sign up to join predictions, leaderboards, and live fan chat.
      </p>

      {signupMutation.isError ? (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-rose-900/70 bg-rose-950/30 px-3 py-2.5 text-sm text-rose-200"
        >
          {formatApiError(signupMutation.error)}
        </div>
      ) : null}

      <form onSubmit={handleSubmit} noValidate className="mt-5 space-y-4">
        <div>
          <label htmlFor="signup-name" className="block text-sm font-medium text-slate-200">
            Name
          </label>
          <input
            id="signup-name"
            name="name"
            type="text"
            autoComplete="name"
            required
            value={name}
            onChange={(event) => {
              setName(event.target.value);
              if (fieldErrors.name) {
                setFieldErrors((prev) => ({ ...prev, name: undefined }));
              }
            }}
            aria-invalid={Boolean(fieldErrors.name)}
            aria-describedby={fieldErrors.name ? 'signup-name-error' : undefined}
            placeholder="Virat Fan"
            className="mt-1.5 block w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
          />
          {fieldErrors.name ? (
            <p id="signup-name-error" className="mt-1 text-xs text-rose-300">
              {fieldErrors.name}
            </p>
          ) : null}
        </div>

        <div>
          <label htmlFor="signup-email" className="block text-sm font-medium text-slate-200">
            Email
          </label>
          <input
            id="signup-email"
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
            aria-describedby={fieldErrors.email ? 'signup-email-error' : undefined}
            placeholder="you@example.com"
            className="mt-1.5 block w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
          />
          {fieldErrors.email ? (
            <p id="signup-email-error" className="mt-1 text-xs text-rose-300">
              {fieldErrors.email}
            </p>
          ) : null}
        </div>

        <div>
          <label htmlFor="signup-password" className="block text-sm font-medium text-slate-200">
            Password
          </label>
          <input
            id="signup-password"
            name="password"
            type="password"
            autoComplete="new-password"
            required
            value={password}
            onChange={(event) => {
              setPassword(event.target.value);
              if (fieldErrors.password) {
                setFieldErrors((prev) => ({ ...prev, password: undefined }));
              }
            }}
            aria-invalid={Boolean(fieldErrors.password)}
            aria-describedby={
              fieldErrors.password ? 'signup-password-error' : 'signup-password-hint'
            }
            placeholder="At least 8 characters"
            className="mt-1.5 block w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
          />
          {fieldErrors.password ? (
            <p id="signup-password-error" className="mt-1 text-xs text-rose-300">
              {fieldErrors.password}
            </p>
          ) : (
            <p id="signup-password-hint" className="mt-1 text-xs text-slate-400">
              Minimum {MIN_PASSWORD_LENGTH} characters.
            </p>
          )}
        </div>

        <button
          type="submit"
          disabled={signupMutation.isPending}
          className="w-full rounded-lg bg-emerald-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition-colors hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {signupMutation.isPending ? 'Creating account…' : 'Create account'}
        </button>
      </form>

      <p className="mt-5 text-center text-xs text-slate-400">
        Already have an account?{' '}
        <Link to="/login" className="font-medium text-emerald-400 hover:text-emerald-300">
          Sign in
        </Link>
      </p>
    </section>
  );
}
