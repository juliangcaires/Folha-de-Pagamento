import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileKey2, ShieldCheck } from "lucide-react";
import { useRef, useState } from "react";
import { ApiError } from "../../api/http";
import { CertificadoLinha, integracaoApi } from "../../api/integracao";
import { Tabela } from "../../components/Tabela";
import { useToast } from "../../components/Toast";
import { Badge, Card, ErroCarga, Vazio } from "../../components/ui";
import { Campo, classeInput } from "../../components/form";
import { PageHeader } from "../../layout/AppLayout";
import { dataBR, hojeISO } from "../../utils/formatar";

export default function Certificado() {
  const qc = useQueryClient();
  const toast = useToast();
  const ref = useRef<HTMLInputElement>(null);
  const empresas = useQuery({ queryKey: ["cert-empresas"], queryFn: integracaoApi.empresas });
  const [empresa, setEmpresa] = useState("");
  const idEmpresa = Number(empresa || empresas.data?.[0]?.id_empresa || 0);
  const lista = useQuery({ queryKey: ["certificados"], queryFn: () => integracaoApi.certificados() });
  const [tipo, setTipo] = useState("A1");
  const [validade, setValidade] = useState("");
  const [senha, setSenha] = useState("");
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [erro, setErro] = useState<ApiError | null>(null);

  const salvar = useMutation({
    mutationFn: () => {
      const fd = new FormData();
      fd.append("id_empresa", String(idEmpresa)); fd.append("tipo", tipo); fd.append("validade", validade); fd.append("senha", senha);
      if (arquivo) fd.append("arquivo", arquivo);
      return integracaoApi.cadastrarCertificado(fd);
    },
    onSuccess: () => { toast.sucesso("Certificado armazenado com segurança. O anterior foi mantido no histórico."); setErro(null); setArquivo(null); setSenha(""); setValidade(""); if (ref.current) ref.current.value = ""; qc.invalidateQueries({ queryKey: ["certificados"] }); qc.invalidateQueries({ queryKey: ["integ-status"] }); },
    onError: (e) => { setErro(e as ApiError); },
  });
  const atuais = (lista.data ?? []).filter((c) => c.situacao === "VIGENTE");
  const atualDaEmpresa = atuais.find((c) => c.id_empresa === idEmpresa);

  return (
    <>
      <PageHeader trilha={["Configurações & Auditoria", "Certificado digital"]} titulo="Certificado digital" subtitulo="Cadastre, substitua e consulte o certificado usado nas transmissões a órgãos governamentais (simuladas)." />
      <div className="grid items-start gap-6 xl:grid-cols-[1fr_1.2fr]">
        <Card titulo="Certificado atual" subtitulo="Exibe a validade; a senha nunca é mostrada.">
          <div className="mt-4"><label className="rotulo" htmlFor="c-emp">Empresa</label>
            <select id="c-emp" className="input" value={String(idEmpresa)} onChange={(e) => setEmpresa(e.target.value)}>{empresas.data?.map((e) => <option key={e.id_empresa} value={e.id_empresa}>{e.nome_empresa}</option>)}</select></div>
          {atualDaEmpresa ? (
            <div className={`mt-4 rounded-xl p-4 ${atualDaEmpresa.valido ? "bg-brand-50" : "bg-danger-bg/60"}`}>
              <div className="flex items-center justify-between"><p className="flex items-center gap-2 font-semibold"><ShieldCheck className="h-4 w-4 text-brand-600" /> Certificado {atualDaEmpresa.tipo}</p><Badge tom={atualDaEmpresa.valido ? "ok" : "danger"}>{atualDaEmpresa.valido ? "Válido" : "Vencido"}</Badge></div>
              <p className="mt-2 text-sm">Validade: <b>{dataBR(atualDaEmpresa.validade)}</b> · {atualDaEmpresa.dias_restantes} dias restantes</p><p className="sub mt-1">{atualDaEmpresa.nome_arquivo}</p>
            </div>) : <p className="mt-4 rounded-lg bg-warn-bg px-3 py-2 text-sm text-warn-fg">Esta empresa não possui certificado digital. As transmissões ficam bloqueadas.</p>}
        </Card>
        <Card titulo="Cadastrar ou substituir certificado" subtitulo="Aceita .pfx ou .p12. O arquivo é mockado e a senha é guardada criptografada.">
          <form className="mt-4 space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); setErro(null); salvar.mutate(); }}>
            <div className="grid gap-4 sm:grid-cols-2">
              <Campo rotulo="Tipo" obrigatorio><select className="input" value={tipo} onChange={(e) => setTipo(e.target.value)}><option>A1</option><option>A3</option></select></Campo>
              <Campo rotulo="Validade" obrigatorio erro={erro?.campos.validade}><input type="date" className={classeInput(erro?.campos.validade)} min={hojeISO()} value={validade} onChange={(e) => setValidade(e.target.value)} /></Campo>
            </div>
            <Campo rotulo="Arquivo do certificado" obrigatorio erro={erro?.campos.arquivo}>
              <input ref={ref} type="file" accept=".pfx,.p12" data-testid="arquivo-certificado" className={classeInput(erro?.campos.arquivo)} onChange={(e) => setArquivo(e.target.files?.[0] ?? null)} /></Campo>
            <Campo rotulo="Senha do certificado" obrigatorio erro={erro?.campos.senha}><input type="password" autoComplete="new-password" className={classeInput(erro?.campos.senha)} value={senha} onChange={(e) => setSenha(e.target.value)} /></Campo>
            {erro && <p role="alert" className="rounded-lg bg-danger-bg px-3 py-2 text-sm text-danger-fg">{erro.message}</p>}
            <button className="btn-primario" type="submit" disabled={salvar.isPending}><FileKey2 className="h-4 w-4" /> {salvar.isPending ? "Validando…" : atualDaEmpresa ? "Substituir certificado" : "Cadastrar certificado"}</button>
          </form>
        </Card>
      </div>
      <Card className="mt-6" titulo="Histórico de certificados" subtitulo="Substituir não apaga: o anterior fica registrado." corpoClasse="p-0 pt-3">
        {lista.isError ? <ErroCarga erro={lista.error} /> : (
          <Tabela<CertificadoLinha> carregando={lista.isLoading} linhas={lista.data} chaveLinha={(c) => c.id_certificado} vazio={<Vazio titulo="Nenhum certificado cadastrado" />}
            colunas={[{ chave: "empresa", titulo: "Empresa" }, { chave: "tipo", titulo: "Tipo" }, { chave: "arq", titulo: "Arquivo", render: (c) => c.nome_arquivo },
              { chave: "validade", titulo: "Validade", render: (c) => dataBR(c.validade) },
              { chave: "sit", titulo: "Situação", render: (c) => <Badge tom={c.situacao === "VIGENTE" ? "ok" : "neutro"}>{c.situacao === "VIGENTE" ? "Vigente" : "Substituído"}</Badge> },
              { chave: "val", titulo: "Prazo", render: (c) => <Badge tom={c.valido ? "ok" : "danger"}>{c.valido ? `${c.dias_restantes} dias` : "Vencido"}</Badge> }]} />
        )}
      </Card>
    </>
  );
}
