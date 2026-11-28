import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CalendarDays, FileUp, Paperclip, X } from "lucide-react";
import { useMemo, useRef, useState } from "react";
import { portalApi, SaldoFerias } from "../../api/portal";
import { ApiError } from "../../api/http";
import { Badge } from "../../components/ui";
import { useToast } from "../../components/Toast";
import { dataBR, hojeISO, somarDias, MESES_LONGOS } from "../../utils/formatar";

function invalidar(qc: ReturnType<typeof useQueryClient>) {
  ["portal-resumo", "portal-ferias", "portal-atestados"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
}

/** Calendário do mês do início das férias, com o período destacado. */
export function MiniCalendario({ inicio, fim }: { inicio: string; fim: string }) {
  const [a, m] = inicio.split("-").map(Number);
  const primeiroDia = new Date(Date.UTC(a, m - 1, 1)).getUTCDay(); // 0 = domingo
  const deslocamento = (primeiroDia + 6) % 7; // semana começa na segunda
  const total = new Date(Date.UTC(a, m, 0)).getUTCDate();
  const iso = (d: number) => `${a}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
  const dentro = (d: number) => iso(d) >= inicio && iso(d) <= fim;
  const continua = fim > iso(total);
  return (
    <div aria-label={`Calendário de ${MESES_LONGOS[m - 1]} de ${a}`}>
      <p className="text-sm font-semibold">{MESES_LONGOS[m - 1]} {a}</p>
      <div className="mt-3 grid grid-cols-7 gap-1 text-center text-[11px] text-ink-muted">
        {["SEG", "TER", "QUA", "QUI", "SEX", "SÁB", "DOM"].map((d) => <span key={d}>{d}</span>)}
        {Array.from({ length: deslocamento }).map((_, i) => <span key={`v${i}`} />)}
        {Array.from({ length: total }, (_, i) => i + 1).map((d) => (
          <span key={d} className={`rounded-md py-1.5 text-xs ${iso(d) === inicio || iso(d) === fim ? "bg-brand-600 font-semibold text-white" : dentro(d) ? "bg-brand-50 text-brand-700" : "text-ink-soft"}`}>{d}</span>
        ))}
      </div>
      {continua && <p className="sub mt-2">Período selecionado · continua em {dataBR(somarDias(iso(total), 1)).slice(0, 5)}</p>}
    </div>
  );
}

export function FormFerias({ saldo, compacto }: { saldo: SaldoFerias | undefined; compacto?: boolean }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [inicio, setInicio] = useState("");
  const [dias, setDias] = useState("14");
  const [abono, setAbono] = useState(false);
  const [erro, setErro] = useState<ApiError | null>(null);
  const n = Number(dias);
  const fim = useMemo(() => (inicio && n >= 1 ? somarDias(inicio, n - 1) : ""), [inicio, n]);
  const retorno = fim ? somarDias(fim, 1) : "";
  const apos = saldo ? saldo.saldo_dias - (n || 0) - (abono ? saldo.abono_dias : 0) : 0;

  const enviar = useMutation({
    mutationFn: () => portalApi.solicitarFerias({ data_inicio: inicio, data_fim: fim, abono_pecuniario: abono }),
    onSuccess: () => { toast.sucesso("Solicitação enviada. Ela aguarda a análise do RH."); setErro(null); setInicio(""); invalidar(qc); },
    onError: (e) => setErro(e as ApiError),
  });
  const semDireito = saldo && !saldo.direito;
  return (
    <div>
      {semDireito && <p className="mb-4 rounded-lg bg-warn-bg px-3 py-2 text-sm text-warn-fg" role="status">{saldo?.motivo}</p>}
      <form onSubmit={(e) => { e.preventDefault(); if (!inicio) { setErro(new ApiError(422, "validacao", "Informe a data de início das férias.", { data_inicio: "Informe a data de início." })); return; } enviar.mutate(); }} noValidate>
        <div className={`grid gap-4 ${compacto ? "" : "sm:grid-cols-2"}`}>
          <div>
            <label className="rotulo" htmlFor="f-inicio">Data de início *</label>
            <input id="f-inicio" type="date" min={hojeISO()} className={`input ${erro?.campos.data_inicio ? "input-erro" : ""}`} value={inicio} disabled={semDireito} onChange={(e) => { setInicio(e.target.value); setErro(null); }} />
          </div>
          <div>
            <label className="rotulo" htmlFor="f-dias">Quantidade de dias *</label>
            <input id="f-dias" type="number" min={1} max={60} className={`input ${erro?.campos.data_fim ? "input-erro" : ""}`} value={dias} disabled={semDireito} onChange={(e) => { setDias(e.target.value); setErro(null); }} />
          </div>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-4 rounded-lg bg-surface px-4 py-3 text-sm">
          <div><p className="sub">Último dia de férias</p><p className="font-semibold">{dataBR(fim || null)}</p></div>
          <div><p className="sub">Retorno ao trabalho</p><p className="font-semibold">{dataBR(retorno || null)}</p></div>
        </div>
        <label className="mt-4 flex items-start gap-3 rounded-lg border border-line p-4">
          <input type="checkbox" role="switch" className="mt-1 h-4 w-4 accent-brand-600" checked={abono} disabled={semDireito} onChange={(e) => { setAbono(e.target.checked); setErro(null); }} />
          <span><span className="block text-sm font-semibold">Abono pecuniário</span><span className="sub">Converter {saldo?.abono_dias ?? 10} dias em abono, conforme elegibilidade.</span></span>
        </label>
        {saldo?.direito && <p className={`mt-3 text-sm font-medium ${apos < 0 ? "text-danger-fg" : "text-brand-700"}`}>Saldo após a solicitação: {apos} dias</p>}
        <p className="sub mt-1">Sujeito à aprovação do RH.</p>
        {erro && <p role="alert" className="mt-3 rounded-lg bg-danger-bg px-3 py-2 text-sm text-danger-fg">{erro.message}</p>}
        <button type="submit" className="btn-primario mt-4" disabled={enviar.isPending || semDireito}><CalendarDays className="h-4 w-4" /> {enviar.isPending ? "Enviando…" : "Solicitar férias"}</button>
      </form>
    </div>
  );
}

export function FormAtestado({ compacto, onPreview }: { compacto?: boolean; onPreview?: (f: File | null) => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const ref = useRef<HTMLInputElement>(null);
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [inicio, setInicio] = useState("");
  const [dias, setDias] = useState("1");
  const [obs, setObs] = useState("");
  const [erro, setErro] = useState<ApiError | null>(null);
  const [arrastando, setArrastando] = useState(false);
  const escolher = (f: File | null) => { setArquivo(f); setErro(null); onPreview?.(f); };

  const enviar = useMutation({
    mutationFn: () => {
      const fd = new FormData();
      if (arquivo) fd.append("arquivo", arquivo);
      fd.append("data_inicio", inicio);
      fd.append("data_fim", somarDias(inicio, Math.max(1, Number(dias)) - 1));
      if (obs.trim()) fd.append("observacao", obs.trim());
      return portalApi.enviarAtestado(fd);
    },
    onSuccess: () => { toast.sucesso("Atestado enviado ao RH para validação."); setErro(null); escolher(null); setInicio(""); setObs(""); invalidar(qc); },
    onError: (e) => setErro(e as ApiError),
  });
  const kb = arquivo ? (arquivo.size / 1024).toFixed(0) : "";
  return (
    <form onSubmit={(e) => { e.preventDefault(); if (!inicio) { setErro(new ApiError(422, "validacao", "Informe a data de início do afastamento.", { data_inicio: "Obrigatório." })); return; } enviar.mutate(); }} noValidate>
      <div onDragOver={(e) => { e.preventDefault(); setArrastando(true); }} onDragLeave={() => setArrastando(false)}
        onDrop={(e) => { e.preventDefault(); setArrastando(false); escolher(e.dataTransfer.files?.[0] ?? null); }}
        className={`flex cursor-pointer flex-col items-center gap-1 rounded-xl border-2 border-dashed px-4 py-6 text-center ${arrastando ? "border-brand-400 bg-brand-50" : erro?.campos.arquivo ? "border-danger-fg/60" : "border-line"}`}
        onClick={() => ref.current?.click()} role="button" tabIndex={0} onKeyDown={(e) => e.key === "Enter" && ref.current?.click()}>
        <FileUp className="h-5 w-5 text-ink-muted" />
        <p className="text-sm font-semibold text-brand-700">Arraste o arquivo ou clique para anexar</p>
        <p className="sub">PDF, JPG ou PNG · até 5 MB</p>
        <input ref={ref} data-testid="arquivo-atestado" type="file" accept=".pdf,.jpg,.jpeg,.png" className="hidden" onChange={(e) => escolher(e.target.files?.[0] ?? null)} />
      </div>
      {erro?.campos.arquivo && <p className="mt-1 text-xs text-danger-fg" role="alert">{erro.campos.arquivo}</p>}
      {arquivo && (
        <div className="mt-3 flex items-center gap-3 rounded-lg border border-line p-3">
          <Paperclip className="h-4 w-4 text-ink-muted" /><div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold">{arquivo.name}</p><p className="sub">{kb} KB · pronto para envio</p></div>
          <button type="button" aria-label="Remover arquivo" onClick={() => escolher(null)}><X className="h-4 w-4 text-ink-muted" /></button>
        </div>
      )}
      <div className={`mt-4 grid gap-4 ${compacto ? "grid-cols-2" : "sm:grid-cols-2"}`}>
        <div><label className="rotulo" htmlFor="a-inicio">Início do afastamento *</label><input id="a-inicio" type="date" className={`input ${erro?.campos.data_inicio ? "input-erro" : ""}`} value={inicio} onChange={(e) => { setInicio(e.target.value); setErro(null); }} /></div>
        <div><label className="rotulo" htmlFor="a-dias">Dias de afastamento *</label><input id="a-dias" type="number" min={1} className="input" value={dias} onChange={(e) => setDias(e.target.value)} /></div>
      </div>
      {inicio && Number(dias) >= 1 && <p className="mt-2 text-sm text-brand-700">Período informado: {dataBR(inicio)} a {dataBR(somarDias(inicio, Number(dias) - 1))}</p>}
      <div className="mt-4"><label className="rotulo" htmlFor="a-obs">Observação para o RH (opcional)</label><textarea id="a-obs" rows={2} maxLength={200} className="input" value={obs} onChange={(e) => setObs(e.target.value)} /></div>
      {erro && !erro.campos.arquivo && <p role="alert" className="mt-3 rounded-lg bg-danger-bg px-3 py-2 text-sm text-danger-fg">{erro.message}</p>}
      {erro?.campos.arquivo && <p role="alert" className="mt-3 rounded-lg bg-danger-bg px-3 py-2 text-sm text-danger-fg">{erro.message}</p>}
      <div className="mt-4 flex items-center justify-between gap-3">
        <p className="flex items-center gap-1.5 text-xs text-ink-muted"><Badge tom="ok">Acesso restrito ao RH</Badge></p>
        <button type="submit" className="btn-primario" disabled={enviar.isPending}>{enviar.isPending ? "Enviando…" : "Enviar atestado"}</button>
      </div>
    </form>
  );
}
