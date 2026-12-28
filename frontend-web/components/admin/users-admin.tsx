"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  activateUser,
  createUser,
  deactivateUser,
  fetchUsers,
  resetUserPassword,
  unlockUser,
  updateUser,
  type ApiResult,
} from "@/lib/api/client";
import type { UserRead, UserRole } from "@/lib/api/schemas";
import {
  describeApiFailure,
  type ErrorFeedback,
} from "@/lib/auth/messages";
import { validateCreateUserInput } from "@/lib/auth/validation";

const ROLES: readonly UserRole[] = ["operador", "supervisor", "repartidor", "admin"];

const SELECT_CLASS =
  "w-full rounded-md border border-border-subtle bg-surface px-3 py-2 text-sm text-content-primary focus:border-goflex-cyan focus:outline-none focus:ring-2 focus:ring-goflex-cyan/30 disabled:bg-surface-elevated";

function roleSelect(
  id: string,
  value: UserRole,
  onChange: (role: UserRole) => void,
  disabled: boolean,
) {
  return (
    <select
      id={id}
      className={SELECT_CLASS}
      value={value}
      disabled={disabled}
      onChange={(event) => onChange(event.target.value as UserRole)}
    >
      {ROLES.map((role) => (
        <option key={role} value={role}>
          {role}
        </option>
      ))}
    </select>
  );
}

function UserRow({
  user,
  isSelf,
  busy,
  onChanged,
  onError,
}: {
  user: UserRead;
  isSelf: boolean;
  busy: boolean;
  onChanged: (result: ApiResult<UserRead>) => void;
  onError: (feedback: ErrorFeedback) => void;
}) {
  const [displayName, setDisplayName] = useState(user.display_name);
  const [role, setRole] = useState<UserRole>(user.role);
  const [temporaryPassword, setTemporaryPassword] = useState("");

  async function run(action: () => Promise<ApiResult<UserRead>>): Promise<void> {
    const result = await action();
    if (result.ok) {
      setTemporaryPassword("");
      onChanged(result);
    } else {
      onError(describeApiFailure(result.status, result.problem));
    }
  }

  function handleSave(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    void run(() =>
      updateUser(user.id, {
        display_name: displayName.trim(),
        role,
      }),
    );
  }

  return (
    <li className="space-y-3 rounded-md border border-border-subtle bg-surface px-4 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium text-content-primary">{user.username}</span>
        <span
          className={
            user.is_active
              ? "rounded-full bg-goflex-emerald/10 px-2 py-0.5 text-xs font-medium text-[#065F46] dark:text-emerald-200"
              : "rounded-full bg-[#EF4444]/10 px-2 py-0.5 text-xs font-medium text-[#991B1B] dark:text-red-200"
          }
        >
          {user.is_active ? "Activo" : "Inactivo"}
        </span>
        {user.is_locked ? (
          <span className="rounded-full bg-goflex-amber/10 px-2 py-0.5 text-xs font-medium text-[#92400E] dark:text-amber-200">
            Bloqueado
          </span>
        ) : null}
        {user.must_change_password ? (
          <span className="rounded-full bg-goflex-cyan/10 px-2 py-0.5 text-xs font-medium text-[#155E75] dark:text-cyan-200">
            Cambio de contraseña pendiente
          </span>
        ) : null}
        {isSelf ? (
          <span className="text-xs text-content-secondary">(tu cuenta)</span>
        ) : null}
      </div>

      <form onSubmit={handleSave} className="grid gap-2 sm:grid-cols-[1fr_12rem_auto]">
        <div>
          <Label htmlFor={`display-${user.id}`}>Nombre visible</Label>
          <Input
            id={`display-${user.id}`}
            value={displayName}
            disabled={busy}
            maxLength={200}
            onChange={(event) => setDisplayName(event.target.value)}
          />
        </div>
        <div>
          <Label htmlFor={`role-${user.id}`}>Rol</Label>
          {roleSelect(`role-${user.id}`, role, setRole, busy)}
        </div>
        <div className="flex items-end">
          <Button type="submit" variant="secondary" disabled={busy}>
            Guardar
          </Button>
        </div>
      </form>

      <div className="flex flex-wrap items-center gap-2">
        {user.is_active ? (
          <Button
            variant="danger"
            disabled={busy || isSelf}
            title={isSelf ? "No podés desactivar tu propia cuenta" : undefined}
            onClick={() => void run(() => deactivateUser(user.id))}
          >
            Desactivar
          </Button>
        ) : (
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() => void run(() => activateUser(user.id))}
          >
            Activar
          </Button>
        )}
        {user.is_locked ? (
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() => void run(() => unlockUser(user.id))}
          >
            Desbloquear
          </Button>
        ) : null}
      </div>

      {!isSelf ? (
        <form
          className="grid gap-2 sm:grid-cols-[1fr_auto]"
          onSubmit={(event) => {
            event.preventDefault();
            void run(() =>
              resetUserPassword(user.id, {
                temporary_password: temporaryPassword,
              }),
            );
          }}
        >
          <div>
            <Label htmlFor={`reset-${user.id}`}>
              Contraseña temporal (exige cambio en el próximo inicio)
            </Label>
            <Input
              id={`reset-${user.id}`}
              type="password"
              autoComplete="new-password"
              value={temporaryPassword}
              disabled={busy}
              maxLength={1024}
              onChange={(event) => setTemporaryPassword(event.target.value)}
            />
          </div>
          <div className="flex items-end">
            <Button type="submit" variant="secondary" disabled={busy}>
              Restablecer
            </Button>
          </div>
        </form>
      ) : null}
    </li>
  );
}

/**
 * Administración de usuarios del portal (SPEC-006 T-019). Alta, edición,
 * activación/desactivación, desbloqueo y reset temporal; el servidor es la
 * autoridad (rechaza auto-reset, temporal débil y protecciones de admin).
 * RF-027, RF-036, RF-039..RF-042, RF-049..RF-054.
 */
export function UsersAdmin() {
  const { session } = useAuth();
  const [users, setUsers] = useState<readonly UserRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<ErrorFeedback | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [role, setRole] = useState<UserRole>("operador");
  const [initialPassword, setInitialPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<{
    username?: string;
    displayName?: string;
    password?: string;
  }>({});

  const load = useCallback(async (): Promise<void> => {
    const result = await fetchUsers({ page: 1, page_size: 100 });
    setLoading(false);
    if (result.ok) {
      setUsers(result.data.items);
    } else {
      setFeedback(describeApiFailure(result.status, result.problem));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  function handleChanged(): void {
    setFeedback(null);
    setSuccess("Operación realizada.");
    setBusy(false);
    void load();
  }

  function handleError(next: ErrorFeedback): void {
    setSuccess(null);
    setFeedback(next);
    setBusy(false);
  }

  async function handleCreate(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    const errors = validateCreateUserInput(username, displayName, initialPassword);
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) {
      return;
    }
    setBusy(true);
    setFeedback(null);
    setSuccess(null);
    const result = await createUser({
      username: username.trim(),
      display_name: displayName.trim(),
      role,
      initial_password: initialPassword,
    });
    setBusy(false);
    if (result.ok) {
      setUsername("");
      setDisplayName("");
      setInitialPassword("");
      setSuccess("Usuario creado.");
      void load();
    } else {
      setFeedback(describeApiFailure(result.status, result.problem));
    }
  }

  const errorText = (value: string | undefined) =>
    value ? (
      <p className="text-xs text-[#B91C1C] dark:text-red-300">{value}</p>
    ) : null;

  return (
    <div className="space-y-8">
      <div aria-live="polite" className="space-y-2">
        {feedback ? (
          <Alert tone={feedback.tone} title={feedback.title}>
            <p>{feedback.message}</p>
            {feedback.correlationId ? (
              <p className="mt-1 text-xs">Correlación: {feedback.correlationId}</p>
            ) : null}
          </Alert>
        ) : null}
        {success ? (
          <Alert tone="success" title="Listo">
            <p>{success}</p>
          </Alert>
        ) : null}
      </div>

      <section aria-labelledby="create-user-heading" className="space-y-4">
        <h2 id="create-user-heading" className="text-lg font-semibold">
          Alta de usuario
        </h2>
        <form
          onSubmit={(event) => void handleCreate(event)}
          className="grid gap-3 sm:grid-cols-2"
          noValidate
        >
          <div className="space-y-1">
            <Label htmlFor="new-username">Usuario</Label>
            <Input
              id="new-username"
              value={username}
              disabled={busy}
              maxLength={64}
              autoComplete="off"
              onChange={(event) => setUsername(event.target.value)}
            />
            {errorText(fieldErrors.username)}
          </div>
          <div className="space-y-1">
            <Label htmlFor="new-display-name">Nombre visible</Label>
            <Input
              id="new-display-name"
              value={displayName}
              disabled={busy}
              maxLength={200}
              onChange={(event) => setDisplayName(event.target.value)}
            />
            {errorText(fieldErrors.displayName)}
          </div>
          <div className="space-y-1">
            <Label htmlFor="new-role">Rol</Label>
            {roleSelect("new-role", role, setRole, busy)}
          </div>
          <div className="space-y-1">
            <Label htmlFor="new-password">Contraseña inicial</Label>
            <Input
              id="new-password"
              type="password"
              autoComplete="new-password"
              value={initialPassword}
              disabled={busy}
              maxLength={1024}
              onChange={(event) => setInitialPassword(event.target.value)}
            />
            {errorText(fieldErrors.password)}
          </div>
          <div>
            <Button type="submit" disabled={busy}>
              {busy ? "Guardando…" : "Crear usuario"}
            </Button>
          </div>
        </form>
      </section>

      <section aria-labelledby="users-list-heading" className="space-y-4">
        <h2 id="users-list-heading" className="text-lg font-semibold">
          Usuarios
        </h2>
        {loading ? (
          <p role="status" className="text-sm text-content-secondary">
            Cargando usuarios…
          </p>
        ) : users.length === 0 ? (
          <p className="text-sm text-content-secondary">
            No hay usuarios para mostrar.
          </p>
        ) : (
          <ul className="space-y-3">
            {users.map((user) => (
              <UserRow
                key={user.id}
                user={user}
                isSelf={session?.user.id === user.id}
                busy={busy}
                onChanged={handleChanged}
                onError={handleError}
              />
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
