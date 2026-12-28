"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { changeOwnPassword } from "@/lib/api/client";
import {
  describeApiFailure,
  type ErrorFeedback,
} from "@/lib/auth/messages";
import {
  validateChangePasswordInput,
  type ChangePasswordFieldErrors,
} from "@/lib/auth/validation";

/**
 * Cambio de contraseña propia (SPEC-006 T-018). El backend valida política y
 * contraseña actual, revoca las sesiones y exige un nuevo inicio de sesión.
 * RF-017..RF-021, RF-051, RF-052.
 */
export function ChangePasswordForm() {
  const { completePasswordChange } = useAuth();
  const currentRef = useRef<HTMLInputElement>(null);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [errors, setErrors] = useState<ChangePasswordFieldErrors>({});
  const [feedback, setFeedback] = useState<ErrorFeedback | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    currentRef.current?.focus();
  }, []);

  function clearFieldError(field: keyof ChangePasswordFieldErrors): void {
    setErrors((current) => {
      if (current[field] === undefined) {
        return current;
      }
      const next = { ...current };
      delete next[field];
      return next;
    });
  }

  async function submit(): Promise<void> {
    const result = await changeOwnPassword({
      current_password: currentPassword,
      new_password: newPassword,
    });
    setBusy(false);
    if (result.ok) {
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      completePasswordChange();
      return;
    }
    setFeedback(describeApiFailure(result.status, result.problem));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    if (busy) {
      return;
    }
    const validation = validateChangePasswordInput(
      currentPassword,
      newPassword,
      confirmPassword,
    );
    if (!validation.ok) {
      setErrors(validation.errors);
      setFeedback(null);
      return;
    }
    setErrors({});
    setFeedback(null);
    setBusy(true);
    void submit();
  }

  const fields = [
    {
      key: "currentPassword" as const,
      id: "change-current-password",
      label: "Contraseña actual",
      value: currentPassword,
      setValue: setCurrentPassword,
      autoComplete: "current-password",
    },
    {
      key: "newPassword" as const,
      id: "change-new-password",
      label: "Nueva contraseña",
      value: newPassword,
      setValue: setNewPassword,
      autoComplete: "new-password",
    },
    {
      key: "confirmPassword" as const,
      id: "change-confirm-password",
      label: "Confirmar nueva contraseña",
      value: confirmPassword,
      setValue: setConfirmPassword,
      autoComplete: "new-password",
    },
  ];

  return (
    <form onSubmit={handleSubmit} className="space-y-4" noValidate>
      {fields.map((field) => (
        <div key={field.key} className="space-y-1">
          <Label htmlFor={field.id}>{field.label}</Label>
          <Input
            ref={field.key === "currentPassword" ? currentRef : undefined}
            id={field.id}
            name={field.id}
            type="password"
            value={field.value}
            onChange={(event) => {
              field.setValue(event.target.value);
              clearFieldError(field.key);
            }}
            autoComplete={field.autoComplete}
            maxLength={1024}
            disabled={busy}
            aria-invalid={errors[field.key] ? true : undefined}
            aria-describedby={
              errors[field.key] ? `${field.id}-error` : undefined
            }
          />
          {errors[field.key] ? (
            <p
              id={`${field.id}-error`}
              className="text-xs text-[#B91C1C] dark:text-red-300"
            >
              {errors[field.key]}
            </p>
          ) : null}
        </div>
      ))}

      <p className="text-xs text-content-secondary">
        Entre 12 y 128 caracteres, con minúscula, mayúscula, dígito y carácter
        especial. Al guardar se cierran todas tus sesiones.
      </p>

      <Button type="submit" disabled={busy} className="w-full">
        {busy ? "Guardando…" : "Cambiar contraseña"}
      </Button>

      <div aria-live="polite">
        {feedback ? (
          <Alert tone={feedback.tone} title={feedback.title}>
            <p>{feedback.message}</p>
            {feedback.correlationId ? (
              <p className="mt-1 text-xs">
                Correlación: {feedback.correlationId}
              </p>
            ) : null}
          </Alert>
        ) : null}
      </div>
    </form>
  );
}
