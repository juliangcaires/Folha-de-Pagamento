"""Colaborador: manutenção, admissão, readmissão, demissão (com alerta de estabilidade) e inativação."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import func, or_, select

from common.auth import Contexto, exige_perfil
from common.erros import Conflito, ErroNegocio
from common.modelos import (Afastamento, Cargo, Colaborador, ColaboradorBeneficio, ConvencaoColetiva, Empresa, EstabilidadeProvisoria,
                            Usuario, linha_para_dict)
from common.paginacao import Pagina
from common.servicos import chamar
from common.tempo import hoje
from common.validadores import apenas_digitos

from ..schemas.cadastro import ColaboradorIn, DemissaoIn, ReadmissaoIn
from ..util import exigir

router = APIRouter()
ANALISTA = exige_perfil("ANALISTA")
F_COL = "Manter Colaborador"
F_ADM = "Registrar admissão/demissão"


def _linha_lista(c: Colaborador, cargo: str, depto: str | None, empresa: str) -> dict:
    return {"id_colaborador": c.id_colaborador, "matricula": c.matricula, "nome_completo": c.nome_completo, "cpf": c.cpf,
            "cargo": cargo, "departamento": depto, "empresa": empresa, "id_empresa": c.id_empresa,
            "data_admissao": c.data_admissao, "data_demissao": c.data_demissao, "salario": c.salario, "situacao": c.situacao}


@router.get("/colaboradores")
def listar(busca: str | None = None, situacao: str | None = None, id_empresa: int | None = None, departamento: str | None = None,
           pag: Pagina = Depends(), ctx: Contexto = Depends(ANALISTA)):
    q = (select(Colaborador, Cargo.nome_cargo, Cargo.departamento, Empresa.nome_empresa)
         .join(Cargo, Cargo.id_cargo == Colaborador.id_cargo).join(Empresa, Empresa.id_empresa == Colaborador.id_empresa)
         .order_by(Colaborador.nome_completo))
    if busca:
        dig = apenas_digitos(busca)
        cond = [Colaborador.nome_completo.like(f"%{busca}%"), Colaborador.matricula.like(f"%{busca}%")]
        if dig:
            cond.append(Colaborador.cpf.like(f"%{dig}%"))
        q = q.where(or_(*cond))
    if situacao:
        q = q.where(Colaborador.situacao == situacao)
    if id_empresa:
        q = q.where(Colaborador.id_empresa == id_empresa)
    if departamento:
        q = q.where(Cargo.departamento == departamento)
    return pag.aplicar(ctx.sessao, q, _linha_lista)


@router.get("/colaboradores/resumo")
def resumo(id_empresa: int | None = None, ctx: Contexto = Depends(ANALISTA)):
    s, h = ctx.sessao, hoje()
    filtro = [Colaborador.id_empresa == id_empresa] if id_empresa else []
    ativos = s.scalar(select(func.count()).select_from(Colaborador).where(Colaborador.situacao == "ATIVO", *filtro))
    adm = s.scalar(select(func.count()).select_from(Colaborador).where(
        func.year(Colaborador.data_admissao) == h.year, func.month(Colaborador.data_admissao) == h.month, *filtro))
    afast = s.scalar(select(func.count(func.distinct(Afastamento.id_colaborador))).select_from(Afastamento)
                     .join(Colaborador, Colaborador.id_colaborador == Afastamento.id_colaborador)
                     .where(Afastamento.data_inicio <= h, or_(Afastamento.data_fim.is_(None), Afastamento.data_fim >= h), *filtro))
    deptos = [d for d in s.scalars(select(Cargo.departamento).distinct().where(Cargo.departamento.is_not(None)).order_by(Cargo.departamento))]
    return {"ativos": ativos, "admissoes_mes": adm, "afastamentos_ativos": afast, "departamentos": deptos}


def _estabilidades_vigentes(ctx: Contexto, id_col: int, em: date) -> list[EstabilidadeProvisoria]:
    q = select(EstabilidadeProvisoria).where(EstabilidadeProvisoria.id_colaborador == id_col, EstabilidadeProvisoria.data_inicio <= em,
                                             or_(EstabilidadeProvisoria.prazo_vigencia.is_(None), EstabilidadeProvisoria.prazo_vigencia >= em))
    return list(ctx.sessao.scalars(q))


@router.get("/colaboradores/{id_}")
def obter(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = exigir(ctx, Colaborador, id_, "Colaborador")
    s = ctx.sessao
    cargo, emp, cct = s.get(Cargo, c.id_cargo), s.get(Empresa, c.id_empresa), s.get(ConvencaoColetiva, c.id_cct)
    usuario = s.scalar(select(Usuario).where(Usuario.id_colaborador == id_))
    est = _estabilidades_vigentes(ctx, id_, hoje())
    return {**linha_para_dict(c), "cargo": cargo.nome_cargo, "departamento": cargo.departamento, "empresa": emp.nome_empresa,
            "convencao": f"{cct.sindicato} ({cct.vigencia_inicio:%d/%m/%Y} a {cct.vigencia_fim:%d/%m/%Y})",
            "usuario": {"login": usuario.login, "ativo": usuario.ativo} if usuario else None,
            "estabilidade_vigente": [{"tipo": e.tipo, "ate": e.prazo_vigencia} for e in est]}


def _validar_refs(ctx: Contexto, d) -> None:
    for modelo, id_, campo, rot in ((Empresa, d.id_empresa, "id_empresa", "Empresa"), (Cargo, d.id_cargo, "id_cargo", "Cargo"),
                                    (ConvencaoColetiva, d.id_cct, "id_cct", "Convenção coletiva")):
        obj = ctx.sessao.get(modelo, id_)
        if obj is None:
            raise ErroNegocio(f"{rot} não encontrado(a).", campos={campo: f"{rot} inexistente."})
        if not getattr(obj, "ativo", True):
            raise ErroNegocio(f"{rot} inativo(a): escolha um registro ativo.", campos={campo: f"{rot} inativo(a)."})


def _proxima_matricula(ctx: Contexto, id_empresa: int) -> str:
    n = 0
    for m in ctx.sessao.scalars(select(Colaborador.matricula).where(Colaborador.id_empresa == id_empresa, Colaborador.matricula.like("COL-%"))):
        try:
            n = max(n, int(m.split("-")[1]))
        except (ValueError, IndexError):
            pass
    return f"COL-{n + 1:04d}"


def _checar_cpf_existente(ctx: Contexto, d: ColaboradorIn, ignorar: int | None = None) -> None:
    ex = ctx.sessao.scalar(select(Colaborador).where(Colaborador.cpf == d.cpf))
    if ex is None or ex.id_colaborador == ignorar:
        return
    if ex.situacao == "ATIVO" and ex.id_empresa == d.id_empresa:
        raise Conflito("Este colaborador já possui vínculo ATIVO nesta empresa (um vínculo ativo por empresa).",
                       campos={"cpf": "Já existe vínculo ativo com este CPF nesta empresa."}, codigo="vinculo_ativo")
    if ex.situacao != "ATIVO":
        raise Conflito(f"Já existe cadastro com este CPF ({ex.nome_completo}, {ex.situacao.lower()}). Use \"Readmitir\" no cadastro dele.",
                       campos={"cpf": "CPF já cadastrado (colaborador desligado/inativo)."}, codigo="cpf_existente",
                       detalhes={"id_colaborador": ex.id_colaborador})
    raise Conflito("Já existe um colaborador com este CPF.", campos={"cpf": "Já existe um colaborador com este CPF."}, codigo="duplicidade")


@router.post("/colaboradores", status_code=201)
def admitir(d: ColaboradorIn, ctx: Contexto = Depends(ANALISTA)):
    _validar_refs(ctx, d)
    _checar_cpf_existente(ctx, d)
    campos = d.model_dump(exclude={"criar_usuario"})
    campos["matricula"] = campos["matricula"] or _proxima_matricula(ctx, d.id_empresa)
    c = Colaborador(**campos, situacao="ATIVO")
    ctx.sessao.add(c)
    ctx.sessao.flush()
    dados = linha_para_dict(c)
    ctx.log(F_ADM, f"Registrou a admissão de '{c.nome_completo}' ({c.matricula})", None, dados)
    ctx.commit()
    resp = {**dados, "usuario_criado": False}
    if d.criar_usuario:
        ok, corpo = chamar("auth", "POST", "/usuarios/colaborador", ctx.token, {"id_colaborador": c.id_colaborador})
        if ok:
            resp.update(usuario_criado=True, login=corpo["login"], senha_provisoria=corpo["senha_provisoria"])
        else:
            resp["aviso"] = ("Colaborador admitido, mas o usuário do portal não foi criado: "
                             + str(corpo.get("mensagem", "erro desconhecido")) + " Crie-o depois em Usuários e perfis.")
    return resp


@router.put("/colaboradores/{id_}")
def alterar(id_: int, d: ColaboradorIn, ctx: Contexto = Depends(ANALISTA)):
    c = exigir(ctx, Colaborador, id_, "Colaborador")
    _validar_refs(ctx, d)
    _checar_cpf_existente(ctx, d, ignorar=id_)
    if c.data_demissao and d.data_admissao > c.data_demissao:
        raise ErroNegocio("A data de admissão não pode ser posterior à data de demissão.", campos={"data_admissao": "Posterior à demissão."})
    antes = linha_para_dict(c)
    for k, v in d.model_dump(exclude={"criar_usuario"}).items():
        if k == "matricula" and not v:
            continue
        setattr(c, k, v)
    ctx.sessao.flush()
    depois = linha_para_dict(c)
    ctx.log(F_COL, f"Alterou os dados de '{c.nome_completo}' ({c.matricula})", antes, depois)
    ctx.commit()
    return depois


def _inativar_usuario(ctx: Contexto, id_col: int) -> bool | None:
    ok, corpo = chamar("auth", "POST", f"/usuarios/colaborador/{id_col}/inativar", ctx.token)
    return corpo.get("inativado") if ok else None


@router.post("/colaboradores/{id_}/demitir")
def demitir(id_: int, d: DemissaoIn, ctx: Contexto = Depends(ANALISTA)):
    c = exigir(ctx, Colaborador, id_, "Colaborador")
    if c.situacao == "DESLIGADO":
        raise ErroNegocio("O colaborador já está desligado.")
    if d.data_demissao < c.data_admissao:
        raise ErroNegocio("A data de demissão não pode ser anterior à data de admissão.",
                          campos={"data_demissao": "Anterior à data de admissão."})
    est = _estabilidades_vigentes(ctx, id_, d.data_demissao)
    if est and not d.confirmar_estabilidade:
        e = max(est, key=lambda x: x.prazo_vigencia or date.max)
        ate = f"{e.prazo_vigencia:%d/%m/%Y}" if e.prazo_vigencia else "prazo indeterminado"
        raise Conflito(f"Colaborador com estabilidade ({e.tipo}) até {ate}. Confirmar mesmo assim?", codigo="estabilidade_vigente",
                       detalhes={"estabilidades": [{"tipo": x.tipo, "ate": x.prazo_vigencia} for x in est]})
    antes = linha_para_dict(c)
    c.situacao, c.data_demissao, c.motivo_demissao = "DESLIGADO", d.data_demissao, d.motivo_demissao
    for v in ctx.sessao.scalars(select(ColaboradorBeneficio).where(ColaboradorBeneficio.id_colaborador == id_,
                                                                   or_(ColaboradorBeneficio.data_fim.is_(None),
                                                                       ColaboradorBeneficio.data_fim > d.data_demissao))):
        v.data_fim = max(d.data_demissao, v.data_inicio)
    ctx.sessao.flush()
    depois = linha_para_dict(c)
    acao = f"Registrou a demissão de '{c.nome_completo}' em {d.data_demissao:%d/%m/%Y}"
    if est:
        acao += " (estabilidade provisória vigente confirmada)"
    ctx.log(F_ADM, acao, antes, {**depois, "estabilidade_confirmada": bool(est)})
    ctx.commit()
    return {**depois, "usuario_inativado": _inativar_usuario(ctx, id_)}


@router.post("/colaboradores/{id_}/readmitir")
def readmitir(id_: int, d: ReadmissaoIn, ctx: Contexto = Depends(ANALISTA)):
    c = exigir(ctx, Colaborador, id_, "Colaborador")
    if c.situacao == "ATIVO":
        raise Conflito("O colaborador já possui vínculo ATIVO.", codigo="vinculo_ativo")
    cargo = exigir(ctx, Cargo, d.id_cargo, "Cargo")
    antes = linha_para_dict(c)
    c.situacao, c.data_admissao, c.id_cargo, c.salario = "ATIVO", d.data_admissao, cargo.id_cargo, d.salario
    c.data_demissao = c.motivo_demissao = None
    ctx.sessao.flush()
    depois = linha_para_dict(c)
    ctx.log_e_commit(F_ADM, f"Registrou a readmissão de '{c.nome_completo}'", antes, depois)
    return depois


@router.post("/colaboradores/{id_}/inativar")
def inativar(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = exigir(ctx, Colaborador, id_, "Colaborador")
    if c.situacao != "ATIVO":
        raise ErroNegocio("Somente colaboradores ativos podem ser inativados.")
    antes = linha_para_dict(c)
    c.situacao = "INATIVO"
    ctx.sessao.flush()
    ctx.log_e_commit(F_COL, f"Inativou o colaborador '{c.nome_completo}'", antes, linha_para_dict(c))
    return {**linha_para_dict(c), "usuario_inativado": _inativar_usuario(ctx, id_)}


@router.post("/colaboradores/{id_}/reativar")
def reativar(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = exigir(ctx, Colaborador, id_, "Colaborador")
    if c.situacao != "INATIVO":
        raise ErroNegocio("Somente colaboradores inativos podem ser reativados.")
    antes = linha_para_dict(c)
    c.situacao = "ATIVO"
    ctx.sessao.flush()
    ctx.log_e_commit(F_COL, f"Reativou o colaborador '{c.nome_completo}'", antes, linha_para_dict(c))
    return linha_para_dict(c)
