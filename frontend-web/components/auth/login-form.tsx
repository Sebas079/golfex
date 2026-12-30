"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  AUTH_MESSAGES,
  describeLoginFailure,
  type ErrorFeedback,
} from "@/lib/auth/messages";
import { homePathForRole } from "@/lib/auth/home";
import {
  validateLoginInput,
  type LoginFieldErrors,
} from "@/lib/auth/validation";

type LoginState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error"; feedback: ErrorFeedback }
  | { status: "success" };

/**
 * Formulario de login del portal web (SPEC-006 T-015).
 * RF-002, RF-005, RF-006, RF-024, RF-055.
 */
export function LoginForm() {
  const router = useRouter();
  const { status, session, sessionMessage, login } = useAuth();
  const usernameRef = useRef<HTMLInputElement>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<LoginFieldErrors>({});
  const [state, setState] = useState<LoginState>({ status: "idle" });

  const busy = state.status === "loading";

  useEffect(() => {
    usernameRef.current?.focus();
  }, []);

  useEffect(() => {
    if (status === "authenticated" && session !== null) {
      router.replace(
        session.user.must_change_password
          ? "/change-password"
          : homePathForRole(session.user.role),
      );
    }
  }, [status, session, router]);

  function clearFieldError(field: keyof LoginFieldErrors): void {
    setErrors((current) => {
      if (current[field] === undefined) {
        return current;
      }
      const next = { ...current };
      delete next[field];
      return next;
    });
  }

  async function submitLogin(
    usernameValue: string,
    passwordValue: string,
  ): Promise<void> {
    const result = await login(usernameValue, passwordValue);
    if (result.ok) {
      setPassword("");
      setState({ status: "success" });
      return;
    }
    setState({
      status: "error",
      feedback: describeLoginFailure(result.status, result.problem),
    });
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    if (busy) {
      return;
    }
    const validation = validateLoginInput(username, password);
    if (!validation.ok) {
      setErrors(validation.errors);
      setState({ status: "idle" });
      return;
    }
    setErrors({});
    setState({ status: "loading" });
    void submitLogin(validation.data.username, validation.data.password);
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4" noValidate>
      {sessionMessage ? (
        <Alert tone="warning" title="Sesión finalizada">
          <p>{sessionMessage}</p>
        </Alert>
      ) : null}

      <div className="space-y-1">
        <Label htmlFor="login-username">Usuario</Label>
        <Input
          id="login-username"
          ref={usernameRef}
          name="username"
          value={username}
          onChange={(event) => {
            setUsername(event.target.value);
            clearFieldError("username");
          }}
          autoComplete="username"
          autoCapitalize="none"
          spellCheck={false}
          maxLength={64}
          disabled={busy}
          aria-invalid={errors.username ? true : undefined}
          aria-describedby={errors.username ? "login-username-error" : undefined}
        />
        {errors.username ? (
          <p
            id="login-username-error"
            className="text-xs text-[#B91C1C] dark:text-red-300"
          >
            {errors.username}
          </p>
        ) : null}
      </div>

      <div className="space-y-1">
        <Label htmlFor="login-password">Contraseña</Label>
        <Input
          id="login-password"
          name="password"
          type="password"
          value={password}
          onChange={(event) => {
            setPassword(event.target.value);
            clearFieldError("password");
          }}
          autoComplete="current-password"
          maxLength={128}
          disabled={busy}
          aria-invalid={errors.password ? true : undefined}
          aria-describedby={errors.password ? "login-password-error" : undefined}
        />
        {errors.password ? (
          <p
            id="login-password-error"
            className="text-xs text-[#B91C1C] dark:text-red-300"
          >
            {errors.password}
          </p>
        ) : null}
      </div>

      <Button type="submit" disabled={busy} className="w-full">
        {busy ? "Ingresando…" : "Iniciar sesión"}
      </Button>

      <p className="text-xs text-content-secondary">
        {AUTH_MESSAGES.lockoutHint}
      </p>

      <div aria-live="polite" className="space-y-2">
        {state.status === "error" ? (
          <Alert tone={state.feedback.tone} title={state.feedback.title}>
            <p>{state.feedback.message}</p>
            {state.feedback.correlationId ? (
              <p className="mt-1 text-xs">
                Correlación: {state.feedback.correlationId}
              </p>
            ) : null}
          </Alert>
        ) : null}
        {state.status === "success" ? (
          <Alert tone="success" title="Sesión iniciada">
            <p>Redirigiendo al portal…</p>
          </Alert>
        ) : null}
      </div>
    </form>
  );
}
