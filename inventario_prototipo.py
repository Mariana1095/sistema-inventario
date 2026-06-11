"""
Sistema de Gestion de Inventarios - Prototipo Inicial
Empresa: Distribuidora El Progreso (caso hipotetico)
Asignatura: Ingenieria de Software
Fase 1 - Desarrollo Inicial del Software
"""

import sqlite3
import datetime
import os

DB_PATH = "inventario.db"


# ─────────────────────────────────────────────
# CONEXION Y CONFIGURACION DE BASE DE DATOS
# ─────────────────────────────────────────────

def conectar():
    """Retorna una conexion a la base de datos SQLite."""
    return sqlite3.connect(DB_PATH)


def inicializar_bd():
    """Crea las tablas si no existen."""
    con = conectar()
    cur = con.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS categorias (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre      TEXT NOT NULL UNIQUE,
            descripcion TEXT
        );

        CREATE TABLE IF NOT EXISTS productos (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo       TEXT NOT NULL UNIQUE,
            nombre       TEXT NOT NULL,
            descripcion  TEXT,
            precio       REAL DEFAULT 0.0,
            stock_actual INTEGER DEFAULT 0,
            stock_minimo INTEGER DEFAULT 5,
            categoria_id INTEGER,
            FOREIGN KEY (categoria_id) REFERENCES categorias(id)
        );

        CREATE TABLE IF NOT EXISTS usuarios (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre     TEXT NOT NULL,
            rol        TEXT NOT NULL CHECK(rol IN ('ADMIN','ALMACEN','GERENTE')),
            email      TEXT UNIQUE
        );

        CREATE TABLE IF NOT EXISTS movimientos (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER NOT NULL,
            usuario_id  INTEGER NOT NULL,
            tipo        TEXT NOT NULL CHECK(tipo IN ('ENTRADA','SALIDA')),
            cantidad    INTEGER NOT NULL,
            fecha       TEXT NOT NULL,
            motivo      TEXT,
            FOREIGN KEY (producto_id) REFERENCES productos(id),
            FOREIGN KEY (usuario_id)  REFERENCES usuarios(id)
        );
    """)

    # Datos de ejemplo iniciales
    cur.execute("SELECT COUNT(*) FROM categorias")
    if cur.fetchone()[0] == 0:
        categorias = [
            ("Limpieza", "Productos de limpieza del hogar"),
            ("Alimentos", "Productos alimenticios no perecederos"),
            ("Papeleria", "Articulos de papeleria y oficina"),
            ("Herramientas", "Herramientas y ferreteria basica"),
        ]
        cur.executemany(
            "INSERT INTO categorias (nombre, descripcion) VALUES (?, ?)", categorias
        )

        productos = [
            ("P001", "Detergente en Polvo 1kg",  "Detergente multiusos", 25.50, 40, 10, 1),
            ("P002", "Escoba de Plastico",        "Escoba resistente",    35.00, 15,  5, 1),
            ("P003", "Arroz Blanco 5lb",          "Arroz grado A",        45.00, 60, 20, 2),
            ("P004", "Aceite Vegetal 1L",         "Aceite comestible",    32.00, 25, 10, 2),
            ("P005", "Cuaderno 100 hojas",        "Cuaderno universitario",18.00, 50, 15, 3),
            ("P006", "Boligrafo Azul (caja x12)", "Boligrafos tinta azul", 22.00, 20,  5, 3),
            ("P007", "Martillo 16oz",             "Martillo de carpintero",95.00,  8,  3, 4),
        ]
        cur.executemany(
            "INSERT INTO productos (codigo,nombre,descripcion,precio,stock_actual,stock_minimo,categoria_id) "
            "VALUES (?,?,?,?,?,?,?)", productos
        )

        usuarios = [
            ("Carlos Mendez",   "ADMIN",   "cmendez@distribuidora.com"),
            ("Ana Garcia",      "ALMACEN", "agarcia@distribuidora.com"),
            ("Roberto Fuentes", "GERENTE", "rfuentes@distribuidora.com"),
        ]
        cur.executemany(
            "INSERT INTO usuarios (nombre, rol, email) VALUES (?, ?, ?)", usuarios
        )

    con.commit()
    con.close()


# ─────────────────────────────────────────────
# FUNCIONES PRINCIPALES DEL SISTEMA
# ─────────────────────────────────────────────

def registrar_producto(codigo, nombre, descripcion, precio, stock_inicial, stock_minimo, categoria_id):
    """Registra un nuevo producto en el inventario."""
    con = conectar()
    cur = con.cursor()
    try:
        cur.execute(
            "INSERT INTO productos (codigo,nombre,descripcion,precio,stock_actual,stock_minimo,categoria_id) "
            "VALUES (?,?,?,?,?,?,?)",
            (codigo, nombre, descripcion, precio, stock_inicial, stock_minimo, categoria_id)
        )
        con.commit()
        print(f"[OK] Producto '{nombre}' registrado con codigo {codigo}.")
        return True
    except sqlite3.IntegrityError:
        print(f"[ERROR] El codigo '{codigo}' ya existe en el sistema.")
        return False
    finally:
        con.close()


def registrar_movimiento(producto_id, usuario_id, tipo, cantidad, motivo=""):
    """
    Registra un movimiento de ENTRADA o SALIDA.
    Actualiza el stock del producto automaticamente.
    Retorna True si el movimiento fue exitoso.
    """
    con = conectar()
    cur = con.cursor()
    try:
        # Verificar que el producto existe
        cur.execute("SELECT nombre, stock_actual, stock_minimo FROM productos WHERE id=?", (producto_id,))
        prod = cur.fetchone()
        if not prod:
            print(f"[ERROR] Producto ID {producto_id} no encontrado.")
            return False

        nombre, stock, stock_min = prod

        if tipo == "SALIDA":
            if cantidad > stock:
                print(f"[ALERTA] Stock insuficiente para '{nombre}'. "
                      f"Stock actual: {stock}, solicitado: {cantidad}.")
                return False
            nuevo_stock = stock - cantidad
        else:  # ENTRADA
            nuevo_stock = stock + cantidad

        # Actualizar stock
        cur.execute("UPDATE productos SET stock_actual=? WHERE id=?", (nuevo_stock, producto_id))

        # Registrar movimiento
        fecha = datetime.datetime.now().isoformat()
        cur.execute(
            "INSERT INTO movimientos (producto_id,usuario_id,tipo,cantidad,fecha,motivo) "
            "VALUES (?,?,?,?,?,?)",
            (producto_id, usuario_id, tipo, cantidad, fecha, motivo)
        )
        con.commit()

        print(f"[OK] {tipo} registrada: {cantidad} unidades de '{nombre}'. "
              f"Stock nuevo: {nuevo_stock}.")

        # Alerta de stock bajo
        if nuevo_stock < stock_min:
            print(f"[ALERTA STOCK BAJO] '{nombre}' tiene {nuevo_stock} unidades "
                  f"(minimo: {stock_min}). Notificar al Gerente.")

        return True
    finally:
        con.close()


def consultar_inventario(categoria_id=None, solo_bajo_stock=False):
    """
    Muestra el inventario actual.
    Se puede filtrar por categoria o mostrar solo productos con stock bajo.
    """
    con = conectar()
    cur = con.cursor()

    query = """
        SELECT p.codigo, p.nombre, c.nombre, p.precio,
               p.stock_actual, p.stock_minimo,
               CASE WHEN p.stock_actual < p.stock_minimo THEN 'BAJO' ELSE 'OK' END AS estado
        FROM productos p
        LEFT JOIN categorias c ON p.categoria_id = c.id
    """
    params = []

    conditions = []
    if categoria_id:
        conditions.append("p.categoria_id = ?")
        params.append(categoria_id)
    if solo_bajo_stock:
        conditions.append("p.stock_actual < p.stock_minimo")

    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY c.nombre, p.nombre"

    cur.execute(query, params)
    filas = cur.fetchall()
    con.close()

    print("\n" + "="*80)
    print(f"{'INVENTARIO - Distribuidora El Progreso':^80}")
    print(f"{'Fecha: ' + datetime.datetime.now().strftime('%d/%m/%Y %H:%M'):^80}")
    print("="*80)
    print(f"{'CODIGO':<8} {'PRODUCTO':<28} {'CATEGORIA':<14} {'PRECIO':>8} "
          f"{'STOCK':>6} {'MIN':>5} {'ESTADO':>6}")
    print("-"*80)

    for fila in filas:
        cod, nom, cat, precio, stock, smin, estado = fila
        estado_fmt = f"\033[91m{estado}\033[0m" if estado == "BAJO" else f"\033[92m{estado}\033[0m"
        print(f"{cod:<8} {nom:<28} {(cat or 'Sin cat'):<14} Q{precio:>7.2f} "
              f"{stock:>6} {smin:>5} {estado:>6}")

    print("="*80)
    print(f"Total de productos: {len(filas)}")
    if filas:
        bajos = sum(1 for f in filas if f[6] == "BAJO")
        if bajos:
            print(f"[ALERTA] {bajos} producto(s) con stock bajo el minimo.")
    print()
    return filas


def generar_reporte_movimientos(dias=30):
    """Genera un reporte de movimientos de los ultimos N dias."""
    con = conectar()
    cur = con.cursor()

    fecha_limite = (datetime.datetime.now() - datetime.timedelta(days=dias)).isoformat()

    cur.execute("""
        SELECT m.fecha, p.codigo, p.nombre, m.tipo, m.cantidad, u.nombre, m.motivo
        FROM movimientos m
        JOIN productos p ON m.producto_id = p.id
        JOIN usuarios u  ON m.usuario_id  = u.id
        WHERE m.fecha >= ?
        ORDER BY m.fecha DESC
    """, (fecha_limite,))

    movs = cur.fetchall()
    con.close()

    print("\n" + "="*90)
    print(f"{'REPORTE DE MOVIMIENTOS - Ultimos ' + str(dias) + ' dias':^90}")
    print("="*90)
    print(f"{'FECHA':<20} {'CODIGO':<8} {'PRODUCTO':<22} {'TIPO':<8} "
          f"{'CANT':>5} {'USUARIO':<18} {'MOTIVO'}")
    print("-"*90)

    total_entradas = total_salidas = 0
    for m in movs:
        fecha, cod, nom, tipo, cant, usuario, motivo = m
        fecha_fmt = fecha[:16].replace("T", " ")
        print(f"{fecha_fmt:<20} {cod:<8} {nom:<22} {tipo:<8} {cant:>5} "
              f"{usuario:<18} {motivo or ''}")
        if tipo == "ENTRADA":
            total_entradas += cant
        else:
            total_salidas += cant

    print("="*90)
    print(f"Total entradas: {total_entradas} unidades  |  Total salidas: {total_salidas} unidades")
    print()
    return movs


def buscar_producto(termino):
    """Busca productos por codigo o nombre (busqueda parcial)."""
    con = conectar()
    cur = con.cursor()
    cur.execute("""
        SELECT p.id, p.codigo, p.nombre, c.nombre, p.stock_actual, p.precio
        FROM productos p
        LEFT JOIN categorias c ON p.categoria_id = c.id
        WHERE p.codigo LIKE ? OR p.nombre LIKE ?
    """, (f"%{termino}%", f"%{termino}%"))
    resultados = cur.fetchall()
    con.close()

    if not resultados:
        print(f"[INFO] No se encontraron productos con '{termino}'.")
    else:
        print(f"\nResultados para '{termino}':")
        for r in resultados:
            pid, cod, nom, cat, stock, precio = r
            print(f"  ID:{pid} | {cod} | {nom} | {cat} | Stock:{stock} | Q{precio:.2f}")
    return resultados


def listar_categorias():
    """Lista todas las categorias disponibles."""
    con = conectar()
    cur = con.cursor()
    cur.execute("SELECT id, nombre, descripcion FROM categorias ORDER BY nombre")
    cats = cur.fetchall()
    con.close()
    print("\nCategorias disponibles:")
    for c in cats:
        print(f"  [{c[0]}] {c[1]} - {c[2]}")
    return cats


# ─────────────────────────────────────────────
# MENU PRINCIPAL (INTERFAZ DE CONSOLA)
# ─────────────────────────────────────────────

def menu_principal():
    """Menu interactivo por consola."""
    inicializar_bd()
    print("\n" + "="*50)
    print("  Sistema de Gestion de Inventarios")
    print("  Distribuidora El Progreso")
    print("="*50)

    while True:
        print("\n--- MENU PRINCIPAL ---")
        print("1. Ver inventario completo")
        print("2. Ver productos con stock bajo")
        print("3. Buscar producto")
        print("4. Registrar nuevo producto")
        print("5. Registrar movimiento (entrada/salida)")
        print("6. Reporte de movimientos (ultimos 30 dias)")
        print("7. Listar categorias")
        print("0. Salir")

        opcion = input("\nSeleccione una opcion: ").strip()

        if opcion == "1":
            consultar_inventario()

        elif opcion == "2":
            consultar_inventario(solo_bajo_stock=True)

        elif opcion == "3":
            termino = input("Ingrese codigo o nombre del producto: ").strip()
            buscar_producto(termino)

        elif opcion == "4":
            listar_categorias()
            print("\nIngrese los datos del nuevo producto:")
            codigo      = input("  Codigo (ej. P010): ").strip()
            nombre      = input("  Nombre: ").strip()
            descripcion = input("  Descripcion: ").strip()
            try:
                precio       = float(input("  Precio (Q): ").strip())
                stock_ini    = int(input("  Stock inicial: ").strip())
                stock_min    = int(input("  Stock minimo: ").strip())
                cat_id       = int(input("  ID Categoria: ").strip())
                registrar_producto(codigo, nombre, descripcion, precio,
                                   stock_ini, stock_min, cat_id)
            except ValueError:
                print("[ERROR] Datos numericos invalidos.")

        elif opcion == "5":
            resultados = buscar_producto(input("Buscar producto (codigo/nombre): ").strip())
            if resultados:
                try:
                    prod_id  = int(input("Ingrese ID del producto: ").strip())
                    tipo     = input("Tipo (ENTRADA/SALIDA): ").strip().upper()
                    cantidad = int(input("Cantidad: ").strip())
                    motivo   = input("Motivo (opcional): ").strip()
                    # Usuario ID 2 = Encargado de Almacen por defecto en demo
                    registrar_movimiento(prod_id, 2, tipo, cantidad, motivo)
                except ValueError:
                    print("[ERROR] Datos invalidos.")

        elif opcion == "6":
            generar_reporte_movimientos(30)

        elif opcion == "7":
            listar_categorias()

        elif opcion == "0":
            print("\nSistema cerrado. Hasta luego.")
            break

        else:
            print("[ERROR] Opcion invalida. Intente de nuevo.")


# ─────────────────────────────────────────────
# DEMO AUTOMATICA (para mostrar funcionalidades)
# ─────────────────────────────────────────────

def demo():
    """Ejecuta una demostracion automatica del sistema."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    inicializar_bd()
    print("\n" + "="*60)
    print("  DEMO - Sistema de Gestion de Inventarios")
    print("  Distribuidora El Progreso")
    print("="*60)

    print("\n[PASO 1] Inventario inicial:")
    consultar_inventario()

    print("[PASO 2] Registrar nuevo producto:")
    registrar_producto("P010", "Cloro Liquido 1L", "Cloro desinfectante",
                       15.00, 30, 10, 1)

    print("\n[PASO 3] Registrar entrada de mercaderia:")
    registrar_movimiento(1, 2, "ENTRADA", 20, "Compra proveedor #45")
    registrar_movimiento(3, 2, "ENTRADA", 50, "Pedido mensual")

    print("\n[PASO 4] Registrar salidas:")
    registrar_movimiento(1, 2, "SALIDA", 35, "Venta cliente SuperMercado XYZ")
    registrar_movimiento(7, 2, "SALIDA", 6, "Venta ferreteria local")  # activa alerta

    print("\n[PASO 5] Inventario actualizado:")
    consultar_inventario()

    print("[PASO 6] Productos con stock bajo:")
    consultar_inventario(solo_bajo_stock=True)

    print("[PASO 7] Reporte de movimientos:")
    generar_reporte_movimientos(30)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "demo":
        demo()
    else:
        menu_principal()
