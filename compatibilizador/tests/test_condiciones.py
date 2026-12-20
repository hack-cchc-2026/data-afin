from compatibilizador import condiciones


def test_lee_plazos_y_requisitos_con_su_cita():
    texto = (
        "1. PLAZOS\nCierre de recepción de ofertas: 08/01/2027 15:00\n2. GARANTÍA\n"
        "El oferente deberá adjuntar una garantía de seriedad de la oferta.\n"
        "La oferta sin garantía será declarada inadmisible."
    )
    pagina = {"ubicacion": {"pagina": 1, "hoja": None, "celdas": None}, "texto": texto}
    salida = condiciones.de_bases(
        {"id_documento": "a" * 64, "nombre_archivo": "Bases.pdf", "paginas": [pagina]}
    )
    (plazo,), (requisito,) = salida["plazos"], salida["requisitos"]
    assert plazo["fecha"].startswith("2027-01-08T15:00")
    assert requisito["cita"]["texto"] in texto
    assert "inadmisible" in requisito["causal"]["texto"]


def bases(*textos, sha="a"):
    return {
        "id_documento": sha * 64,
        "nombre_archivo": "Bases.pdf",
        "paginas": [
            {"ubicacion": {"pagina": n, "hoja": None, "celdas": None}, "texto": t}
            for n, t in enumerate(textos, 1)
        ],
    }


def test_los_plazos_salen_ordenados_y_la_fecha_puede_ir_en_la_linea_siguiente():
    texto = (
        "Cierre de recepción de ofertas\n08-01-2027 a las 15:00\n"
        "Cierre del foro de consultas: 22/12/2026\nEntrega de respuestas: 45/13/2026"
    )
    plazos = condiciones.de_bases(bases(texto))["plazos"]
    assert [(p["clave"], p["fecha"], p["con_hora"]) for p in plazos] == [
        ("cierre_foro", "2026-12-22T00:00", False),
        ("cierre_ofertas", "2027-01-08T15:00", True),
    ]  # la fecha imposible no se inventa ni se corrige
    assert plazos[1]["cita"]["texto"] in texto


def test_quien_asume_un_costo_y_que_documento_manda():
    texto = (
        "5. COSTOS\nLos ensayos de la partida 2.3.1 serán de cargo del contratista.\n"
        "El empalme será de cargo del mandante.\n"
        "6. PRELACIÓN\nEn caso de discrepancia prevalecerán las especificaciones técnicas."
    )
    salida = condiciones.de_bases(bases(texto))
    assert [(c["asume"], c["partidas"]) for c in salida["costos"]] == [
        ("Constructora", ["2.3.1"]),
        ("Mandante", []),
    ]
    assert "prevalecerán" in salida["prelacion"][0]["cita"]["texto"]


def test_un_texto_corriente_no_deja_condiciones():
    salida = condiciones.de_bases(bases("El oferente conoce el terreno. Visita el 10/01/2027."))
    assert salida == {"plazos": [], "requisitos": [], "prelacion": [], "costos": []}


def test_se_leen_todas_las_bases_y_un_plazo_vale_la_primera_vez():
    una = bases("Cierre de recepción de ofertas: 08/01/2027 15:00", sha="a")
    otra = bases(
        "Cierre de recepción de ofertas: 09/01/2027\n1. ANEXOS\n"
        "El oferente deberá presentar el anexo 1.",
        sha="b",
    )
    salida = condiciones.de_todas([una, otra])
    assert [p["fecha"] for p in salida["plazos"]] == ["2027-01-08T15:00"]
    assert salida["requisitos"][0]["cita"]["documento"] == "b" * 16


def test_el_inicio_de_la_recepcion_no_es_el_cierre_y_la_causal_es_del_requisito():
    texto = (
        "Inicio de recepción de ofertas 10/12/2026\n"
        "Cierre de recepción de ofertas 20/12/2026 15:00\n"
        "3. REQUISITOS\n"
        "El oferente deberá presentar el certificado de vigencia. "
        "El oferente deberá asistir a la visita a terreno. "
        "Quien no asista quedará fuera de bases."
    )
    documento = {
        "id_documento": "a" * 64,
        "nombre_archivo": "Bases.pdf",
        "paginas": [{"ubicacion": {"pagina": 1}, "texto": texto}],
    }
    salida = condiciones.de_bases(documento)
    (cierre,) = [p for p in salida["plazos"] if p["clave"] == "cierre_ofertas"]
    assert cierre["fecha"] == "2026-12-20T15:00"
    certificado, visita = salida["requisitos"]
    assert certificado["causal"] is None  # la causal es de la visita, no del certificado
    assert "fuera de bases" in visita["causal"]["texto"]
