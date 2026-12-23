"use client";

import { useState, type FormEvent } from "react";

import { ClientSearch } from "@/components/reception/client-search";
import { PackageResult } from "@/components/reception/package-result";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { createManualReception } from "@/lib/api/client";
import type {
  ClientRead,
  ManualReceptionRequest,
  ReceptionResponse,
} from "@/lib/api/schemas";
import { problemMessage } from "@/lib/http/problem";

interface FormValues {
  tracking_code: string;
  client_name: string;
  client_external_id: string;
  recipient_name: string;
  address: string;
  phone: string;
  weight_grams: string;
  length_cm: string;
  width_cm: string;
  height_cm: string;
  description: string;
}

const EMPTY_FORM: FormValues = {
  tracking_code: "",
  client_name: "",
  client_external_id: "",
  recipient_name: "",
  address: "",
  phone: "",
  weight_grams: "",
  length_cm: "",
  width_cm: "",
  height_cm: "",
  description: "",
};

type FormErrors = Partial<Record<keyof FormValues, string>>;

type SubmitState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "success"; reception: ReceptionResponse }
  | { status: "error"; message: string; correlationId: string | null };

/** Limites de `ManualReceptionRequest` en el OpenAPI. */
const MAX_LENGTH: Partial<Record<keyof FormValues, number>> = {
  tracking_code: 64,
  client_name: 200,
  client_external_id: 128,
  recipient_name: 200,
  address: 500,
  phone: 32,
  description: 1000,
};

const FIELD_LABELS: Record<keyof FormValues, string> = {
  tracking_code: "Código de seguimiento",
  client_name: "Nombre del cliente",
  client_external_id: "ID de cliente",
  recipient_name: "Destinatario",
  address: "Dirección",
  phone: "Teléfono",
  weight_grams: "Peso",
  length_cm: "Largo",
  width_cm: "Ancho",
  height_cm: "Alto",
  description: "Descripción",
};

/** RF-010: obligatorios segun el contrato (el ID es opcional, RF-011). */
const REQUIRED_FIELDS: Array<keyof FormValues> = [
  "tracking_code",
  "client_name",
  "recipient_name",
  "address",
  "phone",
];

interface NumberRule {
  min: number;
  max: number;
  integer?: boolean;
  exclusiveMin?: boolean;
}

const NUMBER_RULES: Array<[keyof FormValues, NumberRule]> = [
  ["weight_grams", { min: 1, max: 1_000_000, integer: true }],
  ["length_cm", { min: 0, max: 10_000, exclusiveMin: true }],
  ["width_cm", { min: 0, max: 10_000, exclusiveMin: true }],
  ["height_cm", { min: 0, max: 10_000, exclusiveMin: true }],
];

function validateNumber(
  value: string,
  label: string,
  rule: NumberRule,
): string | null {
  const text = value.trim();
  if (text.length === 0) {
    return null;
  }

  const parsed = Number(text);
  if (!Number.isFinite(parsed)) {
    return `${label} debe ser un número.`;
  }
  if (rule.integer === true && !Number.isInteger(parsed)) {
    return `${label} debe ser un entero.`;
  }

  const below =
    rule.exclusiveMin === true ? parsed <= rule.min : parsed < rule.min;
  if (below) {
    return rule.exclusiveMin === true
      ? `${label} debe ser mayor que ${rule.min}.`
      : `${label} debe ser al menos ${rule.min}.`;
  }
  if (parsed > rule.max) {
    return `${label} no puede superar ${rule.max}.`;
  }

  return null;
}

function validate(values: FormValues): FormErrors {
  const errors: FormErrors = {};

  for (const field of REQUIRED_FIELDS) {
    if (values[field].trim().length === 0) {
      errors[field] = `${FIELD_LABELS[field]} es obligatorio.`;
    }
  }

  for (const [field, max] of Object.entries(MAX_LENGTH) as Array<
    [keyof FormValues, number]
  >) {
    if (values[field].trim().length > max) {
      errors[field] = `${FIELD_LABELS[field]} no puede superar ${max} caracteres.`;
    }
  }

  for (const [field, rule] of NUMBER_RULES) {
    const message = validateNumber(values[field], FIELD_LABELS[field], rule);
    if (message) {
      errors[field] = message;
    }
  }

  return errors;
}

function toNumber(value: string): number | null {
  const text = value.trim();
  return text.length > 0 ? Number(text) : null;
}

function buildPayload(values: FormValues): ManualReceptionRequest {
  return {
    tracking_code: values.tracking_code.trim(),
    client_name: values.client_name.trim(),
    client_external_id: values.client_external_id.trim() || null,
    recipient_name: values.recipient_name.trim(),
    address: values.address.trim(),
    phone: values.phone.trim(),
    weight_grams: toNumber(values.weight_grams),
    length_cm: toNumber(values.length_cm),
    width_cm: toNumber(values.width_cm),
    height_cm: toNumber(values.height_cm),
    description: values.description.trim() || null,
  };
}

interface TextFieldProps {
  id: keyof FormValues;
  label: string;
  value: string;
  onChange: (value: string) => void;
  error?: string;
  hint?: string;
  inputMode?: "numeric" | "decimal";
  disabled?: boolean;
}

function TextField({
  id,
  label,
  value,
  onChange,
  error,
  hint,
  inputMode,
  disabled = false,
}: TextFieldProps) {
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;

  return (
    <div className="space-y-1">
      <Label htmlFor={id}>{label}</Label>
      <Input
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        inputMode={inputMode}
        disabled={disabled}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : hint ? hintId : undefined}
      />
      {error ? (
        <p id={errorId} className="text-xs text-[#B91C1C] dark:text-red-300">
          {error}
        </p>
      ) : hint ? (
        <p id={hintId} className="text-xs text-content-secondary">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

/**
 * T-011: carga manual para paquetes sin QR o con QR ilegible (RF-008).
 * Valida los campos obligatorios (RF-010) y permite buscar el cliente por
 * nombre o ID (RF-009). Sin ID, el backend usa el cliente generico EXTERNO
 * (RF-011).
 */
export function ManualForm() {
  const [values, setValues] = useState<FormValues>(EMPTY_FORM);
  const [errors, setErrors] = useState<FormErrors>({});
  const [selectedClient, setSelectedClient] = useState<ClientRead | null>(null);
  const [state, setState] = useState<SubmitState>({ status: "idle" });

  const busy = state.status === "loading";

  function updateField(field: keyof FormValues, value: string): void {
    setValues((current) => ({ ...current, [field]: value }));

    if (field === "client_name" || field === "client_external_id") {
      setSelectedClient(null);
    }

    setErrors((current) => {
      if (!(field in current)) {
        return current;
      }
      const next = { ...current };
      delete next[field];
      return next;
    });
  }

  function handleSelect(client: ClientRead | null): void {
    setSelectedClient(client);

    if (!client) {
      setValues((current) => ({
        ...current,
        client_name: "",
        client_external_id: "",
      }));
      return;
    }

    setValues((current) => ({
      ...current,
      client_name: client.name,
      client_external_id: client.external_id ?? "",
    }));
  }

  function resetForm(): void {
    setValues(EMPTY_FORM);
    setErrors({});
    setSelectedClient(null);
    setState({ status: "idle" });
  }

  async function submit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    if (busy) {
      return;
    }

    const nextErrors = validate(values);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      return;
    }

    setState({ status: "loading" });
    const result = await createManualReception(buildPayload(values));

    if (result.ok) {
      setState({ status: "success", reception: result.data });
      setValues(EMPTY_FORM);
      setSelectedClient(null);
      return;
    }

    setState({
      status: "error",
      message: problemMessage(result.problem),
      correlationId: result.problem?.correlation_id ?? null,
    });
  }

  if (state.status === "success") {
    return (
      <div className="space-y-3">
        <PackageResult reception={state.reception} />
        <Button variant="secondary" onClick={resetForm}>
          Cargar otro paquete
        </Button>
      </div>
    );
  }

  return (
    <form
      onSubmit={(event) => {
        void submit(event);
      }}
      className="space-y-8"
      noValidate
    >
      <section className="space-y-3">
        <h2 className="text-lg font-medium text-content-primary">Cliente</h2>
        <ClientSearch
          selected={selectedClient}
          onSelect={handleSelect}
          disabled={busy}
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            id="client_name"
            label="Nombre del cliente *"
            value={values.client_name}
            onChange={(value) => updateField("client_name", value)}
            error={errors.client_name}
            disabled={busy}
          />
          <TextField
            id="client_external_id"
            label="ID de cliente (opcional)"
            value={values.client_external_id}
            onChange={(value) => updateField("client_external_id", value)}
            error={errors.client_external_id}
            hint="Sin ID se usa el cliente genérico EXTERNO (RF-011)."
            disabled={busy}
          />
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-medium text-content-primary">Paquete</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            id="tracking_code"
            label="Código de seguimiento *"
            value={values.tracking_code}
            onChange={(value) => updateField("tracking_code", value)}
            error={errors.tracking_code}
            hint="Código impreso en la etiqueta o leído del QR."
            disabled={busy}
          />
          <TextField
            id="description"
            label="Descripción (opcional)"
            value={values.description}
            onChange={(value) => updateField("description", value)}
            error={errors.description}
            disabled={busy}
          />
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-medium text-content-primary">Destinatario</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            id="recipient_name"
            label="Destinatario *"
            value={values.recipient_name}
            onChange={(value) => updateField("recipient_name", value)}
            error={errors.recipient_name}
            disabled={busy}
          />
          <TextField
            id="phone"
            label="Teléfono *"
            value={values.phone}
            onChange={(value) => updateField("phone", value)}
            error={errors.phone}
            inputMode="numeric"
            disabled={busy}
          />
          <div className="sm:col-span-2">
            <TextField
              id="address"
              label="Dirección *"
              value={values.address}
              onChange={(value) => updateField("address", value)}
              error={errors.address}
              disabled={busy}
            />
          </div>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-medium text-content-primary">
          Medidas (opcionales)
        </h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <TextField
            id="weight_grams"
            label="Peso (gramos)"
            value={values.weight_grams}
            onChange={(value) => updateField("weight_grams", value)}
            error={errors.weight_grams}
            inputMode="numeric"
            disabled={busy}
          />
          <TextField
            id="length_cm"
            label="Largo (cm)"
            value={values.length_cm}
            onChange={(value) => updateField("length_cm", value)}
            error={errors.length_cm}
            inputMode="decimal"
            disabled={busy}
          />
          <TextField
            id="width_cm"
            label="Ancho (cm)"
            value={values.width_cm}
            onChange={(value) => updateField("width_cm", value)}
            error={errors.width_cm}
            inputMode="decimal"
            disabled={busy}
          />
          <TextField
            id="height_cm"
            label="Alto (cm)"
            value={values.height_cm}
            onChange={(value) => updateField("height_cm", value)}
            error={errors.height_cm}
            inputMode="decimal"
            disabled={busy}
          />
        </div>
      </section>

      <div className="space-y-3" aria-live="polite">
        {state.status === "error" ? (
          <Alert tone="error" title="No se pudo registrar">
            <p>{state.message}</p>
            {state.correlationId ? (
              <p className="mt-1 text-xs">Correlacion: {state.correlationId}</p>
            ) : null}
          </Alert>
        ) : null}

        <Button type="submit" disabled={busy}>
          {state.status === "loading" ? "Registrando…" : "Registrar ingreso"}
        </Button>
      </div>
    </form>
  );
}
