import customtkinter as ctk
from ui.componentes.creador_componentes import (
    COLOR_EXITO,
    COLOR_EXITO_HOVER,
    COLOR_FALLO,
    COLOR_FALLO_HOVER,
    FUENTE_TITULOS
)
from ui.componentes.creador_componentes import (
    nueva_caja_texto,
    nuevo_boton,
    nuevo_frame,
    nuevo_label,
    nuevo_modal
)
from bll.gestor_open_food_facts import consultar_producto_en_segundo_plano
from bll.gestor_productos import agregar_producto, buscar_producto_por_codigo

from bll.config_features import HABILITAR_API_PRODUCTOS


class ModalBusquedaAPI:
    """Modal para registrar productos no encontrados en la DB mediante Open Food Facts/UPCitemdb o registro manual."""

    def __init__(self, master, codigo_barras, cantidad=1, on_agregar_manual=None, on_producto_creado=None):

        self.master = master
        self.codigo_barras = codigo_barras
        self.cantidad = cantidad
        self.on_agregar_manual = on_agregar_manual
        self.on_producto_creado = on_producto_creado

        self._animando = False
        self._after_animacion = None
        self._paso_anim = 0

        self.modal = nuevo_modal(master.winfo_toplevel(), "Producto No Registrado", 480, 420)
        if not HABILITAR_API_PRODUCTOS:
            self.modal.withdraw()
            self.modal.after(10, self._ir_a_manual)
            return

        self.modal.focus_force()
        self.modal.bind("<Escape>", lambda e: self.cerrar())

        self.contenedor = nuevo_frame(self.modal, color_fondo="transparent")
        self.contenedor.pack(expand=True, fill="both", padx=22, pady=18)

        self.mostrar_pantalla_inicial()

    def _limpiar_contenedor(self):
        self._detener_animacion()
        for w in self.contenedor.winfo_children():
            w.destroy()

    def _detener_animacion(self):
        self._animando = False
        if self._after_animacion is not None:
            try:
                self.modal.after_cancel(self._after_animacion)
            except Exception:
                pass
            self._after_animacion = None

    def cerrar(self):
        self._detener_animacion()
        if self.modal.winfo_exists():
            self.modal.destroy()

    def _ir_a_manual(self):
        codigo = self.codigo_barras
        self.cerrar()
        if callable(self.on_agregar_manual):
            self.on_agregar_manual(codigo)

    # --- NO ENCONTRADO EN BASE LOCAL ---
    def mostrar_pantalla_inicial(self):
        self._limpiar_contenedor()
        self.modal.geometry("470x310")

        nuevo_label(
            self.contenedor,
            "Código no encontrado en inventario",
            fuente=FUENTE_TITULOS,
            color_texto="#ffffff"
        ).pack(pady=(6, 8))

        nuevo_label(
            self.contenedor,
            f"Código escaneado: {self.codigo_barras}",
            fuente=("Arial", 13, "bold"),
            color_texto="#4fa6ff"
        ).pack(pady=(0, 8))

        nuevo_label(
            self.contenedor,
            "Puedes ir al formulario manual o consultarlo en la nube\nsin detener las ventas en caja.",
            fuente=("Arial", 12),
            color_texto="#b0b0b0"
        ).pack(pady=(0, 18))

        f_btns = nuevo_frame(self.contenedor, color_fondo="transparent")
        f_btns.pack(pady=4)

        nuevo_boton(
            f_btns,
            "Agregar manual",
            comando=self._ir_a_manual,
            color_fondo="#555555",
            color_hover="#777777",
            ancho=165
        ).grid(row=0, column=0, padx=8, pady=5)

        nuevo_boton(
            f_btns,
            "Buscar en la nube",
            comando=self.iniciar_busqueda_api,
            color_fondo=COLOR_EXITO,
            color_hover=COLOR_EXITO_HOVER,
            ancho=175
        ).grid(row=0, column=1, padx=8, pady=5)

        nuevo_boton(
            self.contenedor,
            "Cancelar (Esc)",
            comando=self.cerrar,
            color_fondo=COLOR_FALLO,
            color_hover=COLOR_FALLO_HOVER,
            ancho=140
        ).pack(pady=(14, 0))

    # --- CARGANDO EN SEGUNDO PLANO ---
    def iniciar_busqueda_api(self):
        
        if not HABILITAR_API_PRODUCTOS:
            self._ir_a_manual()
            return

        self._limpiar_contenedor()
        self.modal.geometry("470x300")
        try:
            self.modal.grab_release()
        except Exception:
            pass

        nuevo_label(
            self.contenedor,
            "Consultando en la nube...",
            fuente=FUENTE_TITULOS,
            color_texto="#4fa6ff"
        ).pack(pady=(18, 10))

        self.lbl_anim = nuevo_label(
            self.contenedor,
            "● ○ ○",
            fuente=("Arial", 22, "bold"),
            color_texto="#d4ac0d"
        )
        self.lbl_anim.pack(pady=8)

        nuevo_label(
            self.contenedor,
            "La caja sigue disponible en segundo plano.",
            fuente=("Arial", 11),
            color_texto="#a0a0a0"
        ).pack(pady=(4, 14))

        nuevo_boton(
            self.contenedor,
            "Ocultar / Cancelar",
            comando=self.cerrar,
            color_fondo="#444444",
            color_hover="#666666",
            ancho=160
        ).pack()

        self._animando = True
        self._paso_anim = 0
        self._animar_carga()

        consultar_producto_en_segundo_plano(
            self.codigo_barras,
            on_complete=self._callback_desde_hilo
        )

    def _animar_carga(self):
        if not self._animando or not self.modal.winfo_exists():
            return
        estados = [
            "● ○ ○ ○ ○ ○ ○",
            "○ ● ○ ○ ○ ○ ○", 
            "○ ○ ● ○ ○ ○ ○", 
            "○ ○ ○ ● ○ ○ ○", 
            "○ ○ ○ ○ ● ○ ○", 
            "○ ○ ○ ○ ○ ● ○", 
            "○ ○ ○ ○ ○ ○ ●",
            "○ ○ ○ ○ ○ ● ○",
            "○ ○ ○ ○ ● ○ ○",
            "○ ○ ○ ● ○ ○ ○",
            "○ ○ ● ○ ○ ○ ○",
            "○ ● ○ ○ ○ ○ ○",
            ]
        self.lbl_anim.configure(text=estados[self._paso_anim % len(estados)])
        self._paso_anim += 1
        self._after_animacion = self.modal.after(80, self._animar_carga)

    def _callback_desde_hilo(self, estado, datos, mensaje):
        """Salta del hilo de red al hilo principal de Tkinter."""
        if not self.modal.winfo_exists():
            return
        self.modal.after(0, lambda: self._procesar_resultado_api(estado, datos, mensaje))

    def _procesar_resultado_api(self, estado, datos, mensaje):
        self._detener_animacion()
        if not self.modal.winfo_exists():
            return
        try:
            self.modal.lift()
            self.modal.grab_set()
            self.modal.focus_force()
        except Exception:
            pass

        if estado == "OK" and datos:
            self.mostrar_preview_editable(datos)
        else:
            self.mostrar_pantalla_error(estado, mensaje)

    # --- ESTADO ERROR (404 / SIN CONEXIÓN) ---
    def mostrar_pantalla_error(self, estado, mensaje):
        self._limpiar_contenedor()
        self.modal.geometry("470x300")

        titulo = "No se encontró en la nube" if estado == "NO_ENCONTRADO" else "Sin conexión o error de red"
        nuevo_label(
            self.contenedor,
            titulo,
            fuente=FUENTE_TITULOS,
            color_texto="#d4ac0d"
        ).pack(pady=(8, 8))

        nuevo_label(
            self.contenedor,
            f"{mensaje}\nCódigo: {self.codigo_barras}",
            fuente=("Arial", 12),
            color_texto="#e0e0e0"
        ).pack(pady=(0, 18))

        f_btns = nuevo_frame(self.contenedor, color_fondo="transparent")
        f_btns.pack(pady=4)

        nuevo_boton(
            f_btns,
            "Agregar manual",
            comando=self._ir_a_manual,
            color_fondo=COLOR_EXITO,
            color_hover=COLOR_EXITO_HOVER,
            ancho=155
        ).grid(row=0, column=0, padx=6)

        nuevo_boton(
            f_btns,
            "Reintentar",
            comando=self.iniciar_busqueda_api,
            color_fondo="#1f538d",
            color_hover="#14375e",
            ancho=130
        ).grid(row=0, column=1, padx=6)

        nuevo_boton(
            self.contenedor,
            "Cerrar",
            comando=self.cerrar,
            color_fondo=COLOR_FALLO,
            color_hover=COLOR_FALLO_HOVER,
            ancho=120
        ).pack(pady=(14, 0))

    # --- PREVIEW EDITABLE Y GUARDADO ---
    def mostrar_preview_editable(self, datos):
        self._limpiar_contenedor()
        self.modal.geometry("490x550")

        nuevo_label(
            self.contenedor,
            "Vista previa del producto",
            fuente=FUENTE_TITULOS,
            color_texto=COLOR_EXITO
        ).pack(pady=(2, 4))

        nuevo_label(
            self.contenedor,
            f"Código: {datos['codigo_barras']}  •  Se agregará(n) {self.cantidad} ud(s) al carrito",
            fuente=("Arial", 11, "bold"),
            color_texto="#a0a0a0"
        ).pack(pady=(0, 10))
        
        nuevo_label(
            self.contenedor,
            f"Fuente: {datos.get("fuente", "API")}",
            fuente=("Arial", 11, "bold"),
            color_texto="#a0a0a0"
        ).pack(pady=(0, 10))

        nuevo_label(self.contenedor, "Nombre del producto:", fuente=("Arial", 12, "bold"), poscicion="w").pack(fill="x", padx=25)
        self.entry_nombre = nueva_caja_texto(self.contenedor, placeholder="Nombre del producto", ancho=380)
        self.entry_nombre.pack(pady=(2, 8))
        self.entry_nombre.insert(0, datos["nombre"])

        nuevo_label(self.contenedor, "Costo unitario ($):", fuente=("Arial", 12, "bold"), poscicion="w").pack(fill="x", padx=25)
        self.entry_costo = nueva_caja_texto(self.contenedor, placeholder="Ej: 2000", ancho=380)
        self.entry_costo.pack(pady=(2, 8))
        self.entry_costo.insert(0, "0")

        nuevo_label(self.contenedor, "Precio de venta ($):", fuente=("Arial", 12, "bold"), poscicion="w").pack(fill="x", padx=25)
        self.entry_precio = nueva_caja_texto(self.contenedor, placeholder="Ej: 3000", ancho=380)
        self.entry_precio.pack(pady=(2, 8))

        nuevo_label(self.contenedor, "Stock inicial:", fuente=("Arial", 12, "bold"), poscicion="w").pack(fill="x", padx=25)
        self.entry_stock = nueva_caja_texto(self.contenedor, placeholder="Ej: 10", ancho=380)
        self.entry_stock.pack(pady=(2, 8))
        self.entry_stock.insert(0, str(max(1, self.cantidad)))
        self.entry_stock.bind("<Return>", lambda e: self.guardar_y_agregar())

        self.lbl_error = nuevo_label(self.contenedor, "", fuente=("Arial", 11, "bold"), color_texto=COLOR_FALLO)
        self.lbl_error.pack(pady=(2, 6))

        f_btns = nuevo_frame(self.contenedor, color_fondo="transparent")
        f_btns.pack()

        nuevo_boton(
            f_btns,
            "Guardar y al carrito",
            comando=self.guardar_y_agregar,
            color_fondo=COLOR_EXITO,
            color_hover=COLOR_EXITO_HOVER,
            ancho=175
        ).grid(row=0, column=0, padx=8)

        nuevo_boton(
            f_btns,
            "Cancelar",
            comando=self.cerrar,
            color_fondo=COLOR_FALLO,
            color_hover=COLOR_FALLO_HOVER,
            ancho=125
        ).grid(row=0, column=1, padx=8)

        self.modal.after(50, self.entry_precio.focus)

    def guardar_y_agregar(self):
        nombre = self.entry_nombre.get().strip()
        costo_str = self.entry_costo.get().replace(".", "").strip()
        precio_str = self.entry_precio.get().replace(".", "").strip()
        stock_str = self.entry_stock.get().replace(".", "").strip()

        if not nombre or not precio_str:
            self.lbl_error.configure(text="Nombre y precio de venta son obligatorios.")
            return

        try:
            costo = float(costo_str) if costo_str else 0.0
            precio = float(precio_str)
            stock = int(stock_str) if stock_str else 0

            if costo < 0 or precio <= 0 or stock < 0:
                self.lbl_error.configure(text="Revisa los valores: precio > 0 y sin negativos.")
                return

            if costo > 0 and costo >= precio:
                self.lbl_error.configure(text="El costo no puede ser mayor o igual al precio de venta.")
                return

            exito, msg = agregar_producto(
                nombre=nombre,
                costo=costo,
                precio_venta=precio,
                codigo_barras=self.codigo_barras,
                stock=stock
            )

            if not exito:
                self.lbl_error.configure(text=msg)
                return

            producto_creado = buscar_producto_por_codigo(self.codigo_barras)
            cant = self.cantidad
            self.cerrar()

            if producto_creado and callable(self.on_producto_creado):
                self.on_producto_creado(producto_creado, cant)

        except ValueError:
            self.lbl_error.configure(text="Costo, precio y stock deben ser números válidos.")