from __future__ import annotations

import re
import secrets
import unicodedata

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select

from common.auth import Contexto, exige_perfil, gerar_hash
from common.erros import Conflito, ErroNegocio, ErroValidacao, NaoEncontrado
from common.modelos import Colaborador, Usuario, linha_para_dict
from common.paginacao import Pagina

from ..schemas.usuario import UsuarioAtualiza, UsuarioColaboradorIn, UsuarioIn

router = APIRouter()
FUNC = "Manter Usuário e Perfil de Acesso"


def _saida(u: Usuario, nome_colab: str | None = None) -> dict:
    d = linha_para_dict(u, excluir=("senha",))
    d["colaborador"] = nome_colab
    return d


def _exigir(ctx: Contexto, id_usuario: int) -> Usuario:
    u = ctx.sessao.get(Usuario, id_usuario)
    if u is None:
        raise NaoEncontrado("Usuário não encontrado.")
    return u


def _validar_vinculo(ctx: Contexto, perfil: str, id_colaborador: int | None, ignorar: int | None = None) -> None:
    if perfil == "COLABORADOR" and id_colaborador is None:
        raise ErroValidacao("O perfil Colaborador exige um colaborador vinculado.",
                            campos={"id_colaborador": "Selecione o colaborador."})
    if id_colaborador is not None:
        if ctx.sessao.get(Colaborador, id_colaborador) is None:
            raise ErroValidacao("Colaborador não encontrado.", campos={"id_colaborador": "Colaborador inexistente."})
        outro = ctx.sessao.scalar(select(Usuario).where(Usuario.id_colaborador == id_colaborador))
        if outro is not None and outro.id_usuario != ignorar:
            raise Conflito("Este colaborador já possui usuário.", campos={"id_colaborador": "Colaborador já possui usuário."},
                           codigo="duplicidade")


@router.get("/usuarios")
def listar(busca: str | None = None, perfil: str | None = None, ativo: bool | None = None,
           pag: Pagina = Depends(), ctx: Contexto = Depends(exige_perfil("ADMINISTRADOR"))):
    q = (select(Usuario, Colaborador.nome_completo).join(Colaborador, Colaborador.id_colaborador == Usuario.id_colaborador,
                                                         isouter=True).order_by(Usuario.nome_usuario))
    if busca:
        q = q.where(or_(Usuario.login.like(f"%{busca}%"), Usuario.nome_usuario.like(f"%{busca}%")))
    if perfil:
        q = q.where(Usuario.perfil_acesso == perfil)
    if ativo is not None:
        q = q.where(Usuario.ativo == ativo)
    return pag.aplicar(ctx.sessao, q, _saida)


@router.get("/colaboradores-sem-usuario")
def colaboradores_sem_usuario(ctx: Contexto = Depends(exige_perfil("ADMINISTRADOR"))):
    q = (select(Colaborador.id_colaborador, Colaborador.nome_completo, Colaborador.matricula)
         .where(Colaborador.id_colaborador.not_in(select(Usuario.id_colaborador).where(Usuario.id_colaborador.is_not(None))))
         .order_by(Colaborador.nome_completo))
    return [{"id_colaborador": i, "nome": n, "matricula": m} for i, n, m in ctx.sessao.execute(q)]


@router.get("/usuarios/{id_usuario}")
def obter(id_usuario: int, ctx: Contexto = Depends(exige_perfil("ADMINISTRADOR"))):
    u = _exigir(ctx, id_usuario)
    c = ctx.sessao.get(Colaborador, u.id_colaborador) if u.id_colaborador else None
    return _saida(u, c.nome_completo if c else None)


@router.post("/usuarios", status_code=201)
def criar(dados: UsuarioIn, ctx: Contexto = Depends(exige_perfil("ADMINISTRADOR"))):
    _validar_vinculo(ctx, dados.perfil_acesso, dados.id_colaborador)
    if ctx.sessao.scalar(select(Usuario.id_usuario).where(Usuario.login == dados.login)):
        raise Conflito("Este login já está em uso.", campos={"login": "Este login já está em uso."}, codigo="duplicidade")
    u = Usuario(login=dados.login, nome_usuario=dados.nome_usuario, senha=gerar_hash(dados.senha),
                perfil_acesso=dados.perfil_acesso, id_colaborador=dados.id_colaborador, ativo=dados.ativo)
    ctx.sessao.add(u)
    ctx.sessao.flush()
    ctx.log(FUNC, f"Incluiu o usuário '{u.login}' ({u.perfil_acesso})", None, linha_para_dict(u))
    ctx.commit()
    return _saida(u)


@router.put("/usuarios/{id_usuario}")
def alterar(id_usuario: int, dados: UsuarioAtualiza, ctx: Contexto = Depends(exige_perfil("ADMINISTRADOR"))):
    u = _exigir(ctx, id_usuario)
    if id_usuario == ctx.usuario.id_usuario and (not dados.ativo or dados.perfil_acesso != "ADMINISTRADOR"):
        raise ErroNegocio("Você não pode inativar nem rebaixar o seu próprio usuário.")
    _validar_vinculo(ctx, dados.perfil_acesso, dados.id_colaborador, ignorar=id_usuario)
    antes = linha_para_dict(u)
    u.nome_usuario, u.perfil_acesso, u.id_colaborador, u.ativo = (dados.nome_usuario, dados.perfil_acesso,
                                                                  dados.id_colaborador, dados.ativo)
    if dados.nova_senha:
        u.senha = gerar_hash(dados.nova_senha)
    ctx.sessao.flush()
    ctx.log(FUNC, f"Alterou o usuário '{u.login}'" + (" (senha redefinida)" if dados.nova_senha else ""),
            antes, linha_para_dict(u))
    ctx.commit()
    return _saida(u)


def _definir_ativo(ctx: Contexto, id_usuario: int, ativo: bool) -> dict:
    u = _exigir(ctx, id_usuario)
    if not ativo and id_usuario == ctx.usuario.id_usuario:
        raise ErroNegocio("Você não pode inativar o seu próprio usuário.")
    antes = linha_para_dict(u)
    u.ativo = ativo
    ctx.log_e_commit(FUNC, f"{'Reativou' if ativo else 'Inativou'} o usuário '{u.login}'", antes, linha_para_dict(u))
    return _saida(u)


@router.post("/usuarios/{id_usuario}/inativar")
def inativar(id_usuario: int, ctx: Contexto = Depends(exige_perfil("ADMINISTRADOR"))):
    return _definir_ativo(ctx, id_usuario, False)


@router.post("/usuarios/{id_usuario}/ativar")
def ativar(id_usuario: int, ctx: Contexto = Depends(exige_perfil("ADMINISTRADOR"))):
    return _definir_ativo(ctx, id_usuario, True)


# ---- Usadas pelo cadastro_service (admissão e demissão), por Analista ou Administrador ----------------
def _slug(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", ".", t).strip(".")


@router.post("/usuarios/colaborador", status_code=201)
def criar_usuario_colaborador(dados: UsuarioColaboradorIn, ctx: Contexto = Depends(exige_perfil("ANALISTA", "ADMINISTRADOR"))):
    """Cria o usuário do portal (perfil COLABORADOR) para um colaborador recém-admitido.
    Devolve a senha provisória UMA vez; ela nunca vai para o log."""
    c = ctx.sessao.get(Colaborador, dados.id_colaborador)
    if c is None:
        raise NaoEncontrado("Colaborador não encontrado.")
    if ctx.sessao.scalar(select(Usuario.id_usuario).where(Usuario.id_colaborador == c.id_colaborador)):
        raise Conflito("Este colaborador já possui usuário.", codigo="duplicidade")
    partes = _slug(c.nome_completo).split(".")
    base = dados.login.strip().lower() if dados.login else (f"{partes[0]}.{partes[-1]}" if len(partes) > 1 else partes[0])
    login, n = base, 1
    while ctx.sessao.scalar(select(Usuario.id_usuario).where(Usuario.login == login)):
        n += 1
        login = f"{base}{n}"
    senha = secrets.token_urlsafe(6)
    u = Usuario(login=login, nome_usuario=c.nome_completo, senha=gerar_hash(senha), perfil_acesso="COLABORADOR",
                id_colaborador=c.id_colaborador, ativo=True)
    ctx.sessao.add(u)
    ctx.sessao.flush()
    ctx.log(FUNC, f"Criou o usuário do portal '{login}' na admissão", None, linha_para_dict(u))
    ctx.commit()
    return {**_saida(u, c.nome_completo), "senha_provisoria": senha}


@router.post("/usuarios/colaborador/{id_colaborador}/inativar")
def inativar_usuario_colaborador(id_colaborador: int, ctx: Contexto = Depends(exige_perfil("ANALISTA", "ADMINISTRADOR"))):
    u = ctx.sessao.scalar(select(Usuario).where(Usuario.id_colaborador == id_colaborador))
    if u is None:
        return {"inativado": False}
    if u.perfil_acesso != "COLABORADOR":
        return {"inativado": False, "motivo": "Usuário com perfil administrativo não é inativado pela demissão."}
    antes = linha_para_dict(u)
    u.ativo = False
    ctx.log_e_commit(FUNC, f"Inativou o usuário '{u.login}' (desligamento do colaborador)", antes, linha_para_dict(u))
    return {"inativado": True}
