import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, RefreshCw, Send, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Integracao, integracaoApi, RespostaEnvio, StatusIntegracoes, TipoIntegracao } from "../../api/integracao";
import { useAuth } from "../../auth/AuthContext";
import { useCompetencia } from "../../competencia/CompetenciaContext";
import { Tabela } from "../../components/Tabela";
import { useToast } from "../../components/Toast";
import { Badge, Card, ErroCarga, StatusBadge, Vazio } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { PageHeader } from "../../layout/AppLayout";
import { competenciaLonga, dataBR, dataHoraBR, moeda, numero } from "../../utils/formatar";

const ABAS: { tipo: TipoIntegracao; url: "esocial" | "dctfweb" | "fgts"; nome: string }[] = [
  { tipo: "ESOCIAL", url: "esocial", nome: "eSocial" }, { tipo: "DCTFWEB", url: "dctfweb", nome: "DCTFWeb" }, { tipo: "FGTS_DIGITAL", url: "fgts", nome: "FGTS Digital" },
];

export function CartaoStatus({ nome, st, fechada }: { nome: string; st: StatusIntegracoes["integracoes"][TipoIntegracao] | undefined; fechada: boolean }) {
  const u = st?.ultimo;
  const [tom, texto] = st?.aceito ? (["ok", "Transmitido"] as const) : u ? (["danger", u.status === "REJEITADO" ? "Rejeitado" : "Com falha"] as const) : fechada ? (["warn", "Aguardando envio"] as const) : (["neutro", "Aguardando fechamento"] as const);
  return (
    <div className="card p-5">
      <div className="flex items-center justify-between"><p className="font-semibold">{nome}</p><Badge tom={tom}>{texto}</Badge></div>
      <p className="mt-3 text-2xl font-bold">{st?.aceito ? "Recibo emitido" : u ? "Reenvio liberado" : "Sem envios"}</p>
      <p className="sub mt-1.5">{st?.aceito ? <>Protocolo <b>{st.ultimo?.protocolo}</b></> : u ? "Corrija as críticas e reenvie." : `${st?.tentativas ?? 0} tentativa(s) nesta competência`}</p>
    </div>
  );
}

export default function Transmissoes() {
  const { ativa } = useCompetencia();
  const { usuario } = useAuth();
  const qc = useQueryClient();
  const toast = useToast();
  const [aba, setAba] = useState<TipoIntegracao>("ESOCIAL");
  const [simular, setSimular] = useState(false);
  const [ultima, setUltima] = useState<RespostaEnvio | null>(null);
  const id = ativa?.id_competencia ?? 0;
  const fechada = ativa?.status === "FECHADA";
  const st = useQuery({ queryKey: ["integ-status", id], queryFn: () => integracaoApi.status(id), enabled: !!id });
  const hist = useQuery({ queryKey: ["integ-hist", id, aba], queryFn: () => integracaoApi.historico(id, aba), enabled: !!id });
  const atual = ABAS.find((a) => a.tipo === aba)!;
  const s = st.data?.integracoes[aba];
  const cert = st.data?.certificado;
  const recarregar = () => { qc.invalidateQueries({ queryKey: ["integ-status", id] }); qc.invalidateQueries({ queryKey: ["integ-hist", id] }); };
  const enviar = useMutation({
    mutationFn: () => integracaoApi.transmitir(id, atual.url, simular),
    onSuccess: (r) => { setUltima(r); recarregar(); if (r.status === "ACEITO") toast.sucesso(`${atual.nome} aceito. Protocolo ${r.protocolo}.`); else toast.erro(`${atual.nome} rejeitado: ${r.mensagem}`); },
    onError: (e) => toast.erro(mensagemErro(e)),
  });
  const bloqueio = !fechada ? "A transmissão exige a folha fechada." : s?.aceito ? "Já existe envio ACEITO desta competência." : cert && !cert.valido ? "Certificado digital ausente ou vencido." : undefined;
  const ultimoErro = s?.ultimo && s.ultimo.status !== "ACEITO" && !s.aceito;

  if (!ativa) return <><PageHeader trilha={["Transmissões Governamentais", "Central"]} titulo="Central de transmissões" /><Card><Vazio titulo="Nenhuma competência" /></Card></>;
  return (
    <>
      <PageHeader trilha={["Transmissões Governamentais", "Central"]} titulo="Central de transmissões" subtitulo={`Monitore envios, trate críticas e acompanhe cada recibo · ${competenciaLonga(ativa.mes_ano)} · ${ativa.empresa}`}
        acoes={<>
          <button className="btn-secundario" onClick={recarregar}><RefreshCw className="h-4 w-4" /> Consultar retornos</button>
          <button className="btn-primario" disabled={!!bloqueio || enviar.isPending} title={bloqueio} onClick={() => enviar.mutate()}><Send className="h-4 w-4" /> {ultimoErro ? "Reenviar" : `Transmitir ${atual.nome}`}</button>
        </>} />
      {!fechada && <div className="mb-6 rounded-xl bg-warn-bg px-5 py-3 text-sm text-warn-fg" role="status">A competência está <b>aberta</b>. As transmissões ficam disponíveis depois do fechamento da folha.</div>}
      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {ABAS.map((a) => <CartaoStatus key={a.tipo} nome={a.nome} st={st.data?.integracoes[a.tipo]} fechada={fechada} />)}
        <div className={`card p-5 ${cert?.valido ? "bg-brand-50/70" : "bg-danger-bg/50"}`}>
          <div className="flex items-center justify-between"><p className="flex items-center gap-2 font-semibold"><ShieldCheck className="h-4 w-4 text-brand-600" /> Certificado Digital</p>
            <Badge tom={cert?.valido ? "ok" : "danger"}>{cert?.existe ? `${cert.tipo} • ${cert.valido ? "Válido" : "Vencido"}` : "Ausente"}</Badge></div>
          <p className="mt-3 font-semibold">{cert?.empresa ?? ativa.empresa}</p>
          {cert?.existe ? <p className="sub mt-1">Validade: {dataBR(cert.validade)} · <b>{cert.dias_restantes} dias restantes</b></p> : <p className="sub mt-1">Cadastre o certificado para transmitir.</p>}
          {usuario?.perfil === "ADMINISTRADOR" ? <Link to="/admin/certificado" className="btn-link mt-2">Gerenciar certificados A1 / A3 →</Link> : <p className="sub mt-2">Somente leitura. O certificado é mantido pelo Administrador.</p>}
        </div>
      </div>

      <Card corpoClasse="p-0">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5">
          <div className="flex gap-1" role="tablist">{ABAS.map((a) => (
            <button key={a.tipo} role="tab" aria-selected={aba === a.tipo} onClick={() => setAba(a.tipo)} className={`-mb-px border-b-2 px-4 py-4 text-sm font-semibold ${aba === a.tipo ? "border-brand-600 text-brand-700" : "border-transparent text-ink-muted hover:text-ink"}`}>{a.nome}</button>))}</div>
          <label className="flex items-center gap-2 text-sm text-ink-soft"><input type="checkbox" className="h-4 w-4 accent-brand-600" checked={simular} onChange={(e) => setSimular(e.target.checked)} /> Simular rejeição no próximo envio (demonstração)</label>
        </div>
        {ultima && ultima.tipo === aba && (
          <div className={`m-5 rounded-xl border p-4 text-sm ${ultima.status === "ACEITO" ? "border-brand-200 bg-brand-50" : "border-danger-fg/30 bg-danger-bg/50"}`} role="status">
            <p className="flex items-center gap-2 font-semibold"><StatusBadge status={ultima.status} /> {ultima.protocolo ?? "Sem protocolo"}</p>
            <p className="mt-2">{ultima.mensagem}</p>
            {ultima.resumo && <dl className="mt-3 grid gap-x-8 gap-y-1 sm:grid-cols-2">{Object.entries(ultima.resumo).filter(([, v]) => typeof v !== "object").map(([k, v]) => (
              <div key={k} className="flex justify-between gap-3"><dt className="text-ink-muted">{k.replace(/_/g, " ")}</dt><dd className="font-semibold tabular-nums">{typeof v === "number" && /base|total|valor|fgts|contribuicao|irrf|remuneracao/.test(k) ? moeda(v) : numero(v as number, 0)}</dd></div>))}</dl>}
          </div>
        )}
        {hist.isError ? <ErroCarga erro={hist.error} /> : (
          <Tabela<Integracao> carregando={hist.isLoading} linhas={hist.data} chaveLinha={(i) => i.id_integracao}
            vazio={<Vazio titulo={`Nenhum envio de ${atual.nome}`} texto="Os envios, recibos e críticas desta competência aparecem aqui." />}
            colunas={[
              { chave: "protocolo", titulo: "Lote / recibo", render: (i) => (i.protocolo ? <b>{i.protocolo}</b> : <span className="text-ink-muted">sem recibo</span>) },
              { chave: "data", titulo: "Atualização", render: (i) => dataHoraBR(i.data_hora) }, { chave: "usuario", titulo: "Enviado por", render: (i) => i.usuario ?? "—" },
              { chave: "status", titulo: "Status", render: (i) => <StatusBadge status={i.status} /> },
              { chave: "mensagem", titulo: "Retorno", classe: "max-w-md whitespace-normal", render: (i) => <span className="text-ink-soft">{i.mensagem}</span> },
              { chave: "acao", titulo: "Ação", render: (i) => (i.status === "ACEITO" ? <span className="btn-link"><FileText className="h-4 w-4" /> Ver recibo</span> : !s?.aceito ? <button className="btn-link" disabled={!!bloqueio} title={bloqueio} onClick={() => enviar.mutate()}>Reenviar</button> : null) },
            ]} />
        )}
      </Card>
    </>
  );
}
