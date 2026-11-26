
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, jsonify
)
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from functools import wraps
import os


# ==========================================================
# CONFIGURAÇÃO DO FLASK
# ==========================================================

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static"
)

app.secret_key = "vanguarda-digital-chave-secreta"

DATABASE = os.path.join(app.root_path, "banco.db")


# ==========================================================
# CONEXÃO COM O BANCO
# ==========================================================

def conectar_banco():
    conexao = sqlite3.connect(DATABASE)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")
    return conexao


# ==========================================================
# CRIAÇÃO DO BANCO DE DADOS
# ==========================================================

def criar_banco():

    conexao = conectar_banco()
    cursor = conexao.cursor()

    # ------------------------------------------------------
    # USUÁRIOS
    # ------------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            senha TEXT NOT NULL,
            tipo TEXT NOT NULL DEFAULT 'Aluno',
            data_cadastro TEXT NOT NULL
        )
    """)

    # ------------------------------------------------------
    # LOGINS
    # ------------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS logins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,
            data_login TEXT NOT NULL,
            status TEXT NOT NULL
        )
    """)

    # ------------------------------------------------------
    # ALUNOS
    # ------------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alunos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            serie TEXT NOT NULL,
            curso TEXT NOT NULL,
            sala TEXT NOT NULL,
            usuario_id INTEGER,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        )
    """)

    # ------------------------------------------------------
    # NOTAS DOS ALUNOS
    # ------------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            portugues REAL DEFAULT 0,
            matematica REAL DEFAULT 0,
            fisica REAL DEFAULT 0,
            quimica REAL DEFAULT 0,
            espanhol REAL DEFAULT 0,
            ingles REAL DEFAULT 0,
            FOREIGN KEY (aluno_id) REFERENCES alunos(id)
        )
    """)

    # ------------------------------------------------------
    # PRESENÇAS
    # ------------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS presencas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_id INTEGER NOT NULL,
            porcentagem REAL DEFAULT 0,
            FOREIGN KEY (aluno_id) REFERENCES alunos(id)
        )
    """)

    # ------------------------------------------------------
    # NOTAS DA ÁREA DO PROFESSOR
    # ------------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notas_professor (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            aluno_nome TEXT NOT NULL,
            disciplina TEXT NOT NULL,
            nota1 REAL,
            nota2 REAL,
            nota3 REAL,
            nota4 REAL,
            UNIQUE(aluno_nome, disciplina)
        )
    """)

    # ------------------------------------------------------
    # CRIAR PROFESSOR PADRÃO
    # ------------------------------------------------------

    cursor.execute("""
        SELECT id
        FROM usuarios
        WHERE email = ?
    """, ("professor@vanguarda.com",))

    professor_existente = cursor.fetchone()

    if not professor_existente:

        senha = generate_password_hash("123456")

        cursor.execute("""
            INSERT INTO usuarios
            (nome, email, senha, tipo, data_cadastro)
            VALUES (?, ?, ?, ?, ?)
        """, (
            "Professor Vanguarda",
            "professor@vanguarda.com",
            senha,
            "Professor",
            datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        ))

    conexao.commit()
    conexao.close()


# ==========================================================
# DECORATOR - LOGIN OBRIGATÓRIO
# ==========================================================

def login_obrigatorio(func):

    @wraps(func)
    def wrapper(*args, **kwargs):

        if "usuario_id" not in session:
            return redirect(url_for("login"))

        return func(*args, **kwargs)

    return wrapper


# ==========================================================
# DECORATOR - SOMENTE PROFESSOR
# ==========================================================

def somente_professor(func):

    @wraps(func)
    def wrapper(*args, **kwargs):

        if "usuario_id" not in session:
            return redirect(url_for("login"))

        if session.get("usuario_tipo") != "Professor":

            return """
            <script>
                alert("Acesso permitido somente para professores.");
                window.location.href = "/painel";
            </script>
            """, 403

        return func(*args, **kwargs)

    return wrapper


# ==========================================================
# PÁGINA INICIAL
# ==========================================================

@app.route("/")
def inicio():
    return render_template("index.html")


# ==========================================================
# CADASTRO
# ==========================================================

@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():

    if request.method == "POST":

        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip()
        senha = request.form.get("senha", "")
        confirmar = request.form.get("confirmar-senha", "")

        tipo = request.form.get("tipo", "Aluno").strip()

        if not nome or not email or not senha:
            return """
            <script>
                alert("Preencha todos os campos!");
                history.back();
            </script>
            """

        if tipo not in ["Aluno", "Professor"]:
            tipo = "Aluno"

        if senha != confirmar:
            return """
            <script>
                alert("As senhas não são iguais!");
                history.back();
            </script>
            """

        conexao = conectar_banco()
        cursor = conexao.cursor()

        cursor.execute("""
            SELECT id
            FROM usuarios
            WHERE email = ?
        """, (email,))

        if cursor.fetchone():

            conexao.close()

            return """
            <script>
                alert("Este e-mail já está cadastrado!");
                history.back();
            </script>
            """

        senha_protegida = generate_password_hash(senha)

        data = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

        cursor.execute("""
            INSERT INTO usuarios
            (nome, email, senha, tipo, data_cadastro)
            VALUES (?, ?, ?, ?, ?)
        """, (
            nome,
            email,
            senha_protegida,
            tipo,
            data
        ))

        usuario_id = cursor.lastrowid

        # Criar aluno automaticamente

        if tipo == "Aluno":

            cursor.execute("""
                INSERT INTO alunos
                (nome, serie, curso, sala, usuario_id)
                VALUES (?, ?, ?, ?, ?)
            """, (
                nome,
                "1º Ano",
                "Informática para Internet",
                "A",
                usuario_id
            ))

            aluno_id = cursor.lastrowid

            cursor.execute("""
                INSERT INTO notas (aluno_id)
                VALUES (?)
            """, (aluno_id,))

            cursor.execute("""
                INSERT INTO presencas
                (aluno_id, porcentagem)
                VALUES (?, ?)
            """, (aluno_id, 100))

        conexao.commit()
        conexao.close()

        return """
        <script>
            alert("Cadastro realizado com sucesso!");
            window.location.href = "/login";
        </script>
        """

    return render_template("cadastro.html")


# ==========================================================
# LOGIN
# ==========================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip()
        senha = request.form.get("senha", "")

        conexao = conectar_banco()
        cursor = conexao.cursor()

        cursor.execute("""
            SELECT *
            FROM usuarios
            WHERE email = ?
        """, (email,))

        usuario = cursor.fetchone()

        data = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

        if usuario and check_password_hash(usuario["senha"], senha):

            cursor.execute("""
                INSERT INTO logins
                (email, data_login, status)
                VALUES (?, ?, ?)
            """, (email, data, "Sucesso"))

            conexao.commit()
            conexao.close()

            session.clear()

            session["usuario_id"] = usuario["id"]
            session["usuario_nome"] = usuario["nome"]
            session["usuario_email"] = usuario["email"]
            session["usuario_tipo"] = usuario["tipo"]

            return redirect(url_for("painel"))

        cursor.execute("""
            INSERT INTO logins
            (email, data_login, status)
            VALUES (?, ?, ?)
        """, (email, data, "Falhou"))

        conexao.commit()
        conexao.close()

        return """
        <script>
            alert("E-mail ou senha incorretos!");
            window.location.href = "/login";
        </script>
        """

    return render_template("login.html")


# ==========================================================
# PAINEL
# ==========================================================

@app.route("/painel")
@login_obrigatorio
def painel():

    return render_template(
        "painel.html",
        nome=session["usuario_nome"],
        email=session["usuario_email"],
        tipo=session["usuario_tipo"]
    )


# ==========================================================
# LISTAR ALUNOS
# ==========================================================

@app.route("/alunos")
@login_obrigatorio
def alunos():

    conexao = conectar_banco()

    lista_alunos = conexao.execute("""
        SELECT *
        FROM alunos
        ORDER BY nome ASC
    """).fetchall()

    conexao.close()

    return render_template(
        "alunos.html",
        alunos=lista_alunos,
        tipo=session["usuario_tipo"]
    )


# ==========================================================
# DETALHES DO ALUNO
# ==========================================================

@app.route("/aluno/<int:aluno_id>")
@login_obrigatorio
def detalhes_aluno(aluno_id):

    conexao = conectar_banco()

    aluno = conexao.execute("""
        SELECT *
        FROM alunos
        WHERE id = ?
    """, (aluno_id,)).fetchone()

    conexao.close()

    if not aluno:
        return "Aluno não encontrado.", 404

    return render_template(
        "detalhes_aluno.html",
        aluno=aluno,
        tipo=session["usuario_tipo"]
    )


# ==========================================================
# VER NOTAS
# ==========================================================

@app.route("/aluno/<int:aluno_id>/notas")
@login_obrigatorio
def ver_notas(aluno_id):

    conexao = conectar_banco()

    aluno = conexao.execute("""
        SELECT *
        FROM alunos
        WHERE id = ?
    """, (aluno_id,)).fetchone()

    if not aluno:
        conexao.close()
        return "Aluno não encontrado.", 404

    notas = conexao.execute("""
        SELECT *
        FROM notas
        WHERE aluno_id = ?
    """, (aluno_id,)).fetchone()

    conexao.close()

    return render_template(
        "notas.html",
        aluno=aluno,
        notas=notas
    )


# ==========================================================
# VER PRESENÇA
# ==========================================================

@app.route("/aluno/<int:aluno_id>/presenca")
@login_obrigatorio
def ver_presenca(aluno_id):

    conexao = conectar_banco()

    aluno = conexao.execute("""
        SELECT *
        FROM alunos
        WHERE id = ?
    """, (aluno_id,)).fetchone()

    if not aluno:
        conexao.close()
        return "Aluno não encontrado.", 404

    presenca = conexao.execute("""
        SELECT *
        FROM presencas
        WHERE aluno_id = ?
    """, (aluno_id,)).fetchone()

    conexao.close()

    return render_template(
        "resenca.html",
        aluno=aluno,
        presenca=presenca
    )


# ==========================================================
# EDITAR NOTAS E PRESENÇA
# ==========================================================

@app.route(
    "/aluno/<int:aluno_id>/editar",
    methods=["GET", "POST"]
)
@login_obrigatorio
@somente_professor
def editar_aluno(aluno_id):

    conexao = conectar_banco()

    aluno = conexao.execute("""
        SELECT *
        FROM alunos
        WHERE id = ?
    """, (aluno_id,)).fetchone()

    if not aluno:
        conexao.close()
        return "Aluno não encontrado.", 404

    if request.method == "POST":

        try:
            portugues = float(request.form.get("portugues", 0))
            matematica = float(request.form.get("matematica", 0))
            fisica = float(request.form.get("fisica", 0))
            quimica = float(request.form.get("quimica", 0))
            espanhol = float(request.form.get("espanhol", 0))
            ingles = float(request.form.get("ingles", 0))
            porcentagem = float(request.form.get("porcentagem", 0))

            valores = [
                portugues, matematica, fisica,
                quimica, espanhol, ingles
            ]

            if any(nota < 0 or nota > 10 for nota in valores):
                raise ValueError

            if not 0 <= porcentagem <= 100:
                raise ValueError

        except (TypeError, ValueError):

            conexao.close()

            return """
            <script>
                alert("Confira os valores informados.");
                history.back();
            </script>
            """

        cursor = conexao.cursor()

        cursor.execute("""
            INSERT INTO notas (
                aluno_id, portugues, matematica,
                fisica, quimica, espanhol, ingles
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(aluno_id) DO UPDATE SET
                portugues = excluded.portugues,
                matematica = excluded.matematica,
                fisica = excluded.fisica,
                quimica = excluded.quimica,
                espanhol = excluded.espanhol,
                ingles = excluded.ingles
        """, (
            aluno_id,
            portugues,
            matematica,
            fisica,
            quimica,
            espanhol,
            ingles
        ))

        cursor.execute("""
            UPDATE presencas
            SET porcentagem = ?
            WHERE aluno_id = ?
        """, (porcentagem, aluno_id))

        if cursor.rowcount == 0:
            cursor.execute("""
                INSERT INTO presencas (aluno_id, porcentagem)
                VALUES (?, ?)
            """, (aluno_id, porcentagem))

        conexao.commit()
        conexao.close()

        return redirect(url_for("detalhes_aluno", aluno_id=aluno_id))

    notas = conexao.execute("""
        SELECT *
        FROM notas
        WHERE aluno_id = ?
    """, (aluno_id,)).fetchone()

    presenca = conexao.execute("""
        SELECT *
        FROM presencas
        WHERE aluno_id = ?
    """, (aluno_id,)).fetchone()

    conexao.close()

    return render_template(
        "editar_aluno.html",
        aluno=aluno,
        notas=notas,
        presenca=presenca
    )


# ==========================================================
# HISTÓRICO DE LOGINS
# ==========================================================

@app.route("/historico-logins")
@login_obrigatorio
@somente_professor
def historico_logins():

    conexao = conectar_banco()

    logins = conexao.execute("""
        SELECT *
        FROM logins
        ORDER BY id DESC
    """).fetchall()

    conexao.close()

    return render_template(
        "historico.html",
        logins=logins
    )


# ==========================================================
# SAIR DA CONTA
# ==========================================================

@app.route("/sair")
def sair():

    session.clear()

    return redirect(url_for("login"))


# ==========================================================
# ÁREA DO PROFESSOR
# ==========================================================

@app.route("/professor")
@login_obrigatorio
@somente_professor
def professor():

    conexao = conectar_banco()

    lista_alunos = conexao.execute("""
        SELECT id, nome, serie, curso, sala
        FROM alunos
        ORDER BY nome ASC
    """).fetchall()

    conexao.close()

    return render_template(
        "professor.html",
        nome=session["usuario_nome"],
        email=session["usuario_email"],
        tipo=session["usuario_tipo"],
        alunos=lista_alunos
    )


# ==========================================================
# API - CARREGAR E SALVAR NOTAS DO PROFESSOR
# ==========================================================

@app.route(
    "/api/professor/notas",
    methods=["GET", "POST"]
)
@login_obrigatorio
@somente_professor
def api_notas_professor():

    # ------------------------------------------------------
    # CARREGAR NOTAS
    # ------------------------------------------------------

    if request.method == "GET":

        aluno = request.args.get("aluno", "").strip()
        disciplina = request.args.get("disciplina", "").strip()

        if not aluno or not disciplina:
            return jsonify({
                "erro": "Informe o aluno e a disciplina."
            }), 400

        conexao = conectar_banco()

        registro = conexao.execute("""
            SELECT nota1, nota2, nota3, nota4
            FROM notas_professor
            WHERE aluno_nome = ?
            AND disciplina = ?
        """, (aluno, disciplina)).fetchone()

        conexao.close()

        if registro:

            return jsonify({
                "notas": [
                    registro["nota1"],
                    registro["nota2"],
                    registro["nota3"],
                    registro["nota4"]
                ]
            })

        return jsonify({
            "notas": ["", "", "", ""]
        })

    # ------------------------------------------------------
    # RECEBER E VALIDAR NOTAS
    # ------------------------------------------------------

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        return jsonify({
            "erro": "Dados inválidos."
        }), 400

    aluno = str(dados.get("aluno", "")).strip()
    disciplina = str(dados.get("disciplina", "")).strip()
    notas = dados.get("notas")

    if not aluno or not disciplina:
        return jsonify({
            "erro": "Selecione o aluno e a disciplina."
        }), 400

    if not isinstance(notas, list) or len(notas) != 4:
        return jsonify({
            "erro": "Informe as quatro notas."
        }), 400

    notas_validadas = []

    for nota in notas:

        if nota is None or nota == "":
            notas_validadas.append(None)
            continue

        try:
            valor = float(nota)

        except (TypeError, ValueError):

            return jsonify({
                "erro": "Todas as notas devem ser numéricas."
            }), 400

        if not 0 <= valor <= 10:

            return jsonify({
                "erro": "As notas devem estar entre 0 e 10."
            }), 400

        notas_validadas.append(valor)

    # ------------------------------------------------------
    # SALVAR NO BANCO DE DADOS
    # ------------------------------------------------------

    try:

        conexao = conectar_banco()

        conexao.execute("""
            INSERT INTO notas_professor (
                aluno_nome,
                disciplina,
                nota1,
                nota2,
                nota3,
                nota4
            )
            VALUES (?, ?, ?, ?, ?, ?)

            ON CONFLICT(aluno_nome, disciplina)
            DO UPDATE SET
                nota1 = excluded.nota1,
                nota2 = excluded.nota2,
                nota3 = excluded.nota3,
                nota4 = excluded.nota4
        """, (
            aluno,
            disciplina,
            *notas_validadas
        ))

        conexao.commit()
        conexao.close()

        return jsonify({
            "mensagem": "Notas salvas no banco de dados!",
            "sucesso": True
        })

    except sqlite3.Error:

        app.logger.exception(
            "Erro ao salvar notas do professor."
        )

        return jsonify({
            "erro": "Não foi possível salvar as notas."
        }), 500


# ==========================================================
# INICIALIZAÇÃO
# ==========================================================

if __name__ == "__main__":

    criar_banco()

    app.run(
        debug=True
    )
