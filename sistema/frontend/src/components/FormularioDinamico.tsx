import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useMemo } from "react";
import { FieldValues, useForm } from "react-hook-form";
import { z, ZodTypeAny } from "zod";
import { ApiError } from "../api/http";
import { Campo, classeInput } from "./form";
import { useToast } from "./Toast";
import { mascaraCnpj, mascaraCpf, mascaraTelefone } from "../utils/mascaras";

export interface CampoCfg {
  nome: string;
  rotulo: string;
  tipo: "texto" | "textarea" | "numero" | "dinheiro" | "data" | "select" | "bool" | "cpf" | "cnpj" | "telefone" | "senha" | "email";
  obrigatorio?: boolean;
  dica?: string;
  opcoes?: { valor: string | number; rotulo: string }[];
  vazio?: string;
  largura?: 1 | 2;
  desabilitado?: boolean;
  maxLength?: number;
  max?: number;
  oculto?: boolean;
}

const MSG = (r: string) => `${r} é obrigatório(a).`;

function schemaDoCampo(c: CampoCfg): ZodTypeAny {
  const obrig = !!c.obrigatorio && !c.desabilitado;
  switch (c.tipo) {
    case "bool": return z.boolean().default(false);
    case "numero":
    case "dinheiro": {
      const base = z.number({ invalid_type_error: `${c.rotulo}: informe um número.`, required_error: MSG(c.rotulo) });
      const lim = c.max !== undefined ? base.max(c.max, `${c.rotulo} não pode passar de ${c.max}.`) : base;
      const nn = lim.min(0, `${c.rotulo} não pode ser negativo.`);
      return z.preprocess((v) => (v === "" || v === null || v === undefined ? undefined : Number(String(v).replace(",", "."))),
        obrig ? nn : nn.nullable().optional()).transform((v) => (v === undefined ? null : v));
    }
    case "select": {
      const numerico = c.opcoes?.length ? typeof c.opcoes[0].valor === "number" : false;
      const conv = (v: unknown) => (v === "" || v === null || v === undefined ? undefined : numerico ? Number(v) : String(v));
      const t = numerico ? z.number({ required_error: MSG(c.rotulo), invalid_type_error: MSG(c.rotulo) }) : z.string({ required_error: MSG(c.rotulo) });
      return z.preprocess(conv, obrig ? t : t.nullable().optional()).transform((v) => (v === undefined ? null : v));
    }
    case "email":
      return obrig ? z.string().trim().min(1, MSG(c.rotulo)).email("E-mail inválido.")
        : z.string().trim().nullable().optional().refine((v) => !v || /^\S+@\S+\.\S+$/.test(v), "E-mail inválido.").transform((v) => v || null);
    default:
      return obrig ? z.string({ required_error: MSG(c.rotulo) }).trim().min(1, MSG(c.rotulo))
        : z.string().trim().nullable().optional().transform((v) => (v ? v : null));
  }
}

export function montarSchema(campos: CampoCfg[]) {
  return z.object(Object.fromEntries(campos.filter((c) => !c.oculto).map((c) => [c.nome, schemaDoCampo(c)])));
}

function valorInicial(c: CampoCfg, v: unknown) {
  if (c.tipo === "bool") return Boolean(v);
  if (v === null || v === undefined) return "";
  if (c.tipo === "cpf") return mascaraCpf(String(v));
  if (c.tipo === "cnpj") return mascaraCnpj(String(v));
  if (c.tipo === "telefone") return mascaraTelefone(String(v));
  return v as string | number;
}

/** Formulário gerado a partir de uma lista de campos (RHF + Zod). Erros de API por campo são exibidos nos campos. */
export function FormularioDinamico({ id, campos, valores, onSalvar, colunas = 2 }: {
  id: string; campos: CampoCfg[]; valores: object;
  onSalvar: (v: Record<string, unknown>) => Promise<unknown> | unknown; colunas?: 1 | 2;
}) {
  const toast = useToast();
  const visiveis = campos.filter((c) => !c.oculto);
  const schema = useMemo(() => montarSchema(campos), [campos]);
  const padrao = useMemo(() => Object.fromEntries(visiveis.map((c) => [c.nome, valorInicial(c, (valores as Record<string, unknown>)[c.nome])])), [valores, campos]); // eslint-disable-line
  const form = useForm<FieldValues>({ resolver: zodResolver(schema) as never, defaultValues: padrao });
  const { register, handleSubmit, formState: { errors }, reset } = form;
  useEffect(() => { reset(padrao); }, [padrao, reset]);

  const enviar = handleSubmit(async (v) => {
    try {
      await onSalvar(v);
    } catch (e) {
      if (e instanceof ApiError) {
        Object.entries(e.campos).forEach(([campo, msg]) => form.setError(campo, { type: "server", message: msg }));
        toast.erro(e.message);
      } else toast.erro(e instanceof Error ? e.message : "Erro inesperado.");
    }
  }, () => toast.erro("Há campos obrigatórios não informados ou inválidos."));

  return (
    <form id={id} onSubmit={enviar} noValidate className={`grid gap-x-4 gap-y-4 ${colunas === 2 ? "sm:grid-cols-2" : ""}`}>
      {visiveis.map((c) => {
        const erro = errors[c.nome]?.message as string | undefined;
        const span = c.largura === 2 || c.tipo === "textarea" ? "sm:col-span-2" : "";
        if (c.tipo === "bool") {
          return (
            <div key={c.nome} className={span || "sm:col-span-2"}>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" disabled={c.desabilitado} className="h-4 w-4 accent-brand-600" {...register(c.nome)} /> {c.rotulo}
              </label>
              {c.dica && <p className="mt-1 text-xs text-ink-muted">{c.dica}</p>}
            </div>
          );
        }
        const mask = c.tipo === "cpf" ? mascaraCpf : c.tipo === "cnpj" ? mascaraCnpj : c.tipo === "telefone" ? mascaraTelefone : null;
        const reg = register(c.nome, mask ? { onChange: (e) => { e.target.value = mask(e.target.value); } } : undefined);
        return (
          <Campo key={c.nome} rotulo={c.rotulo} obrigatorio={c.obrigatorio} erro={erro} dica={c.dica} className={span}>
            {c.tipo === "select" ? (
              <select className={classeInput(erro)} disabled={c.desabilitado} {...reg}>
                <option value="">{c.vazio ?? "Selecione…"}</option>
                {c.opcoes?.map((o) => <option key={o.valor} value={o.valor}>{o.rotulo}</option>)}
              </select>
            ) : c.tipo === "textarea" ? (
              <textarea rows={3} maxLength={c.maxLength} className={classeInput(erro)} disabled={c.desabilitado} {...reg} />
            ) : (
              <input
                className={classeInput(erro)} disabled={c.desabilitado} maxLength={c.maxLength} {...reg}
                type={c.tipo === "data" ? "date" : c.tipo === "senha" ? "password" : c.tipo === "numero" || c.tipo === "dinheiro" ? "number" : "text"}
                step={c.tipo === "dinheiro" ? "0.01" : c.tipo === "numero" ? "any" : undefined}
                inputMode={c.tipo === "cpf" || c.tipo === "cnpj" || c.tipo === "telefone" ? "numeric" : undefined}
                autoComplete={c.tipo === "senha" ? "new-password" : "off"}
              />
            )}
          </Campo>
        );
      })}
    </form>
  );
}

export type { z };
