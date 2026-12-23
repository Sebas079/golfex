"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { DuplicateDialog } from "@/components/reception/duplicate-dialog";
import { PackageResult } from "@/components/reception/package-result";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { scanReception } from "@/lib/api/client";
import type {
  ReceptionResponse,
  ScanReceptionRequest,
} from "@/lib/api/schemas";
import { problemMessage, type Problem } from "@/lib/http/problem";
import { parseQrPayload } from "@/lib/qr/parse";

type ScanState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "success"; reception: ReceptionResponse }
  | { status: "error"; message: string; correlationId: string | null }
  | { status: "duplicate"; payload: ScanReceptionRequest; problem: Problem };

/**
 * T-009/T-010 (respaldo web): registra un ingreso pegando el contenido del QR,
 * con estados de carga, error, exito y confirmacion de duplicado. El escaneo
 * principal se hace desde la app Android (T-018..T-020).
 */
export function ScanForm() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [code, setCode] = useState("");
  const [state, setState] = useState<ScanState>({ status: "idle" });
  const [pending, setPending] = useState(false);

  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  const busy = state.status === "loading" || pending;

  function focusScanner(): void {
    inputRef.current?.focus();
  }

  async function register(payload: ScanReceptionRequest): Promise<void> {
    const result = await scanReception(payload);

    if (result.ok) {
      setState({ status: "success", reception: result.data });
      setCode("");
      focusScanner();
      return;
    }

    if (result.status === 409 && result.problem?.requires_confirmation) {
      setState({ status: "duplicate", payload, problem: result.problem });
      return;
    }

    setState({
      status: "error",
      message: problemMessage(result.problem),
      correlationId: result.problem?.correlation_id ?? null,
    });
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    if (busy) {
      return;
    }

    const parsed = parseQrPayload(code);
    if (!parsed.ok) {
      setState({
        status: "error",
        message: parsed.message,
        correlationId: null,
      });
      return;
    }

    setState({ status: "loading" });
    void register(parsed.value);
  }

  async function confirmDuplicate(): Promise<void> {
    if (state.status !== "duplicate") {
      return;
    }

    const payload: ScanReceptionRequest = {
      ...state.payload,
      confirm_duplicate: true,
    };
    setPending(true);
    const result = await scanReception(payload);
    setPending(false);

    if (result.ok) {
      setState({ status: "success", reception: result.data });
      setCode("");
      focusScanner();
      return;
    }

    setState({
      status: "error",
      message: problemMessage(result.problem),
      correlationId: result.problem?.correlation_id ?? null,
    });
  }

  function rejectDuplicate(): void {
    setState({ status: "idle" });
    setCode("");
    focusScanner();
  }

  function scanAnother(): void {
    setState({ status: "idle" });
    focusScanner();
  }

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit} className="space-y-3" noValidate>
        <div className="space-y-1">
          <Label htmlFor="qr-payload">Contenido del QR</Label>
          <Input
            id="qr-payload"
            ref={inputRef}
            value={code}
            onChange={(event) => setCode(event.target.value)}
            placeholder='{"id":"4212345678","sender_id":"ML-..."}'
            autoComplete="off"
            spellCheck={false}
            disabled={busy}
            aria-describedby="qr-help"
          />
          <p id="qr-help" className="text-xs text-content-secondary">
            Pega el contenido del QR (JSON o líneas clave:valor). El escaneo
            principal se hace desde la app Android.
          </p>
        </div>

        <Button type="submit" disabled={busy || code.trim().length === 0}>
          {state.status === "loading" ? "Registrando…" : "Registrar ingreso"}
        </Button>
      </form>

      <div aria-live="polite">
        {state.status === "error" ? (
          <Alert tone="error" title="No se pudo registrar">
            <p>{state.message}</p>
            {state.correlationId ? (
              <p className="mt-1 text-xs">
                Correlación: {state.correlationId}
              </p>
            ) : null}
          </Alert>
        ) : null}
      </div>

      {state.status === "success" ? (
        <div className="space-y-3">
          <PackageResult reception={state.reception} />
          <Button variant="secondary" onClick={scanAnother}>
            Escanear otro paquete
          </Button>
        </div>
      ) : null}

      <DuplicateDialog
        open={state.status === "duplicate"}
        problem={state.status === "duplicate" ? state.problem : null}
        pending={pending}
        onConfirm={() => {
          void confirmDuplicate();
        }}
        onReject={rejectDuplicate}
      />
    </div>
  );
}
