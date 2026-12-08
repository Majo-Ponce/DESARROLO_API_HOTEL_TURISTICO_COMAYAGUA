"""
Resetea la contraseña de TODAS las cuentas de administrador y recepcionista,
sin importar qué correo tengan en este momento (busca por ROL, no por email).

Uso:
  1. Copia este archivo a la raíz de tu proyecto (junto a main.py, database.py).
  2. Ejecuta:  python resetear_personal.py
  3. Anota los correos y contraseñas que te muestre al final.
"""
from database import obtener_conexion
from seguridad import hashear_password

PASSWORD_POR_ROL = {
    "administrador": "Password.administrador",
    "recepcionista": "Password.recepcionista",
}


def resetear():
    resumen = []
    with obtener_conexion() as con:
        for rol, password_temporal in PASSWORD_POR_ROL.items():
            cuentas = con.execute(
                "SELECT id_usuario, email FROM usuarios WHERE rol = ?", (rol,)
            ).fetchall()
            if not cuentas:
                print(f"(No hay ninguna cuenta con rol '{rol}' todavía.)")
                continue
            nuevo_hash = hashear_password(password_temporal)
            for fila in cuentas:
                con.execute(
                    "UPDATE usuarios SET password_hash = ?, debe_cambiar_password = 1 "
                    "WHERE id_usuario = ?",
                    (nuevo_hash, fila["id_usuario"]),
                )
                resumen.append((fila["email"], rol, password_temporal))

    print()
    print("Listo. Contraseñas temporales activas ahora mismo:")
    for email, rol, password_temporal in resumen:
        print(f"  [{rol}] {email}  ->  {password_temporal}")
    print()
    print("El sistema te va a pedir cambiarla apenas inicies sesión con cada una.")


if __name__ == "__main__":
    resetear()