import { useMutation } from "@tanstack/react-query";
import { CloudDownload, FileUp } from "lucide-react";
import { useRef, useState } from "react";
import { integracaoApi, RespostaEnvio, ResumoPonto } from "../../api/integracao";
import { useRecarregarFolha } from "../../components/StatusFolha";
import { useToast } from "../../components/Toast";
import { Badge } from "../../components/ui";
import { mensagemErro } from "../../components/form";

/** Importar ponto eletrônico: arquivo CSV ou "buscar do sistema de ponto" (mock). Só em competência ABERTA. */
export default function PontoPanel({ idCompetencia, aberta, simular, onFeito }: { idCompetencia: number; aberta: boolean; simular: boolean; onFeito?: () => void }) {
  const toast = useToast();
  const recarregar = useRecarregarFolha();
  const ref = useRef<HTMLInputElement>(null);
  const [res, setRes] = useState<(RespostaEnvio & { resumo: ResumoPonto | null }) | null>(null);
  const depois = (r: RespostaEnvio & { resumo: ResumoPonto | null }) => {
    setRes(r); recarregar(); onFeito?.();
    if (r.status === "ACEITO") toast.sucesso(`Ponto importado: ${r.resumo?.eventos_criados ?? 0} evento(s) criado(s).`); else toast.erro(r.mensagem ?? "Falha na importação.");
  };
  const csv = useMutation({ mutationFn: (f: File) => { const fd = new FormData(); fd.append("arquivo", f); return integracaoApi.pontoCsv(idCompetencia, fd, simular); }, onSuccess: depois, onError: (e) => toast.erro(mensagemErro(e)) });
  const buscar = useMutation({ mutationFn: () => integracaoApi.pontoBuscar(idCompetencia, simular), onSuccess: depois, onError: (e) => toast.erro(mensagemErro(e)) });
  const dica = aberta ? undefined : "Competência fechada: a importação de ponto só é permitida em competência aberta.";
  return (
    <div>
      <p className="text-sm text-ink-soft">Os registros viram eventos <b>PENDENTE</b> da competência (HE 50%, HE 100%, faltas e adicional noturno). Registros repetidos não geram eventos duplicados.</p>
      <p className="sub mt-1">Formato do CSV: <code>matricula_ou_cpf;data;he50;he100;faltas;adicional_noturno</code></p>
      <div className="mt-4 flex flex-wrap gap-2">
        <input ref={ref} type="file" accept=".csv,.txt" className="hidden" data-testid="arquivo-ponto" onChange={(e) => { const f = e.target.files?.[0]; if (f) csv.mutate(f); e.target.value = ""; }} />
        <button className="btn-secundario" disabled={!aberta || csv.isPending} title={dica} onClick={() => ref.current?.click()}><FileUp className="h-4 w-4" /> {csv.isPending ? "Importando…" : "Importar arquivo CSV"}</button>
        <button className="btn-primario" disabled={!aberta || buscar.isPending} title={dica} onClick={() => buscar.mutate()}><CloudDownload className="h-4 w-4" /> {buscar.isPending ? "Buscando…" : "Buscar do sistema de ponto"}</button>
      </div>
      {res && (
        <div className="mt-4 rounded-xl border border-line p-4 text-sm" role="status">
          <p className="flex items-center gap-2"><Badge tom={res.status === "ACEITO" ? "ok" : "danger"}>{res.status}</Badge> {res.protocolo ?? ""}</p>
          <p className="mt-2">{res.mensagem}</p>
          {res.resumo && res.resumo.inconsistencias.length > 0 && (
            <ul className="mt-3 list-disc space-y-1 pl-5 text-warn-fg">{res.resumo.inconsistencias.slice(0, 8).map((i, k) => <li key={k}>Linha {i.linha}: {i.mensagem}</li>)}</ul>
          )}
        </div>
      )}
    </div>
  );
}
