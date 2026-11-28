import { zodResolver } from "@hookform/resolvers/zod";
import { ReactNode } from "react";
import { FieldValues, Path, useForm, UseFormReturn } from "react-hook-form";
import { z, ZodTypeAny } from "zod";
import { ApiError } from "../api/http";

/** Rótulo + controle + mensagem de erro. Campos obrigatórios levam "*". */
export function Campo({ rotulo, obrigatorio, erro, dica, children, className = "" }: {
  rotulo: string; obrigatorio?: boolean; erro?: string; dica?: string; children: ReactNode; className?: string;
}) {
  return (
    <div className={className}>
      <label className="rotulo">{rotulo}{obrigatorio && <span className="text-danger-fg"> *</span>}</label>
      {children}
      {erro ? <p className="mt-1 text-xs text-danger-fg" role="alert">{erro}</p> : dica ? <p className="mt-1 text-xs text-ink-muted">{dica}</p> : null}
    </div>
  );
}

export const classeInput = (erro?: string) => `input ${erro ? "input-erro" : ""}`;

/** useForm com Zod e atalho para despejar os erros por campo vindos da API ({campos}). */
export function useFormulario<S extends ZodTypeAny>(schema: S, valores: z.infer<S>) {
  const form = useForm<z.infer<S> & FieldValues>({ resolver: zodResolver(schema), defaultValues: valores as never, mode: "onSubmit" });
  return form;
}

export function aplicarErrosApi<T extends FieldValues>(form: UseFormReturn<T>, e: unknown): string {
  if (e instanceof ApiError) {
    Object.entries(e.campos).forEach(([campo, msg]) => form.setError(campo as Path<T>, { type: "server", message: msg }));
    return e.message;
  }
  return e instanceof Error ? e.message : "Erro inesperado.";
}

export function mensagemErro(e: unknown): string {
  return e instanceof Error ? e.message : "Erro inesperado.";
}

// ---- helpers de schema (mensagens em português) -------------------------------------------------
export const textoObrig = (rotulo = "Campo") => z.string({ required_error: `${rotulo} é obrigatório.` }).trim().min(1, `${rotulo} é obrigatório.`);
export const dataObrig = (rotulo = "Data") => z.string().min(1, `${rotulo} é obrigatória.`);
export const numeroObrig = (rotulo = "Valor") => z.coerce.number({ invalid_type_error: `${rotulo} inválido.` }).refine((n) => !Number.isNaN(n), `${rotulo} inválido.`);
export const numeroOpc = z.preprocess((v) => (v === "" || v === null || v === undefined ? null : Number(v)), z.number().nullable());
export const textoOpc = z.string().nullable().optional().transform((v) => (v ? v : null));
