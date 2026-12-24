# Gestores
from bll.gestor_ventas import registrar_venta, obtener_ventas_pendientes, eliminar_venta_pendiente
from bll.gestor_productos import buscar_producto_por_codigo, buscar_productos_por_nombre
from bll.gestor_caja import *
from bll.gestor_impresora import abrir_cajon_monedero
# Componentes
from ui.componentes.configuracion_componentes import *
from ui.componentes.creador_componentes import *
# Modales/Pop-ups
from ui.modales.modal_cobro import ModalCobro
from ui.modales.modal_guardar import ModalGuardar
from ui.modales.modal_cierre_caja import ModalCierreCaja
# Paneles
from ui.vistas.secciones.panel_carrito import PanelCarrito
from ui.vistas.secciones.panel_recibo import PanelRecibo
from ui.vistas.secciones.panel_autocompletado import PanelAutocompletado

from bll.config_features import HABILITAR_API_PRODUCTOS

PLACEHOLDER_BUSQUEDA = "Código o Nombre..."


# --- CREACION VISTA CAJA ---
class VistaCaja(ConfiguracionComponentes):
    def __init__(self, master):
        super().__init__(master)
        self._after_placeholder = None

        self.frame_principal = nuevo_frame(self)
        self.frame_principal.pack(fill="both", expand=True)

        self.verificar_estado_caja()

    # --- HELPERS DE ESTADO / FOCO ---
    def _cancelar_timer_placeholder(self):
        if self._after_placeholder is not None:
            try:
                self.after_cancel(self._after_placeholder)
            except Exception:
                pass
            self._after_placeholder = None

    def _mostrar_aviso_entry(self, texto, color, ms=1800, devolver_foco=True):
        if not hasattr(self, "entry_buscar_prod") or not self.entry_buscar_prod.winfo_exists():
            return
        self._cancelar_timer_placeholder()

        if hasattr(self, "autocompletado") and hasattr(self.autocompletado, "ocultar"):
            try:
                self.autocompletado.ocultar()
            except Exception:
                pass

        # Si ya había otro aviso activo (ej. amarillo → rojo), restaura estado interno antes de cambiarlo
        if getattr(self.entry_buscar_prod, "_placeholder_text_active", False):
            try:
                self.entry_buscar_prod._deactivate_placeholder()
            except Exception:
                pass

        self.entry_buscar_prod.delete(0, "end")
        self.entry_buscar_prod.configure(placeholder_text=texto, placeholder_text_color=color)

        # Sacar el foco del entry evita el focus fantasma y permite pintar el placeholder
        self.winfo_toplevel().focus_set()
        try:
            self.entry_buscar_prod._is_focused = False
            self.entry_buscar_prod._activate_placeholder()
        except Exception:
            pass

        def _restaurar():
            self._after_placeholder = None
            if not self.winfo_exists() or not hasattr(self, "entry_buscar_prod") or not self.entry_buscar_prod.winfo_exists():
                return

            if getattr(self.entry_buscar_prod, "_placeholder_text_active", False):
                try:
                    self.entry_buscar_prod._deactivate_placeholder()
                except Exception:
                    pass

            self.entry_buscar_prod.configure(placeholder_text=PLACEHOLDER_BUSQUEDA, placeholder_text_color="gray")

            foco_actual = self.focus_get()
            widgets_propios = (
                None,
                self,
                self.frame_principal,
                self.winfo_toplevel(),
                self.entry_buscar_prod,
                getattr(self.entry_buscar_prod, "_entry", None),
            )
            if devolver_foco and foco_actual in widgets_propios:
                self.entry_buscar_prod.focus_set()
            elif self.entry_buscar_prod.get() == "":
                try:
                    self.entry_buscar_prod._is_focused = False
                    self.entry_buscar_prod._activate_placeholder()
                except Exception:
                    pass

        self._after_placeholder = self.after(ms, _restaurar)

    # --- VERIFICAR SI LA CAJA ESTÁ ACTIVA ---
    def verificar_estado_caja(self):
        """Consulta al BLL y dibuja la interfaz correspondiente."""
        caja_activa = obtener_caja_abierta()
        
        for widget in self.frame_principal.winfo_children():
            widget.destroy()
            
        if caja_activa:
            self.mostrar_pantalla_ventas(caja_activa)
        else:
            self.mostrar_pantalla_apertura()

    # --- MENÚ APERTURA DE CAJA ---
    def mostrar_pantalla_apertura(self):
        frame_centro = nuevo_frame(self.frame_principal)
        frame_centro.pack(expand=True)

        caja_incompleta = obtener_caja_incompleta()
        if caja_incompleta:
            f_alerta = nuevo_frame(frame_centro, color_fondo="#3a2810", radio_esquinas=10)
            f_alerta.pack(fill="x", padx=20, pady=(10, 20))

            nuevo_label(
                f_alerta,
                "⚠️ Cierre Inesperado Detectado",
                fuente=("Arial", 15, "bold"),
                color_texto="#d4ac0d"
            ).pack(pady=(12, 4), padx=20)

            nuevo_label(
                f_alerta,
                f"La caja de {caja_incompleta['encargado']} abierta el {caja_incompleta['fecha_apertura']}\nse cerró inesperadamente y quedó incompleta.",
                fuente=("Arial", 12),
                color_texto="#ffffff"
            ).pack(pady=(0, 10), padx=20)

            nuevo_boton(
                f_alerta,
                "Recuperar Caja Anterior",
                comando=lambda cid=caja_incompleta['id']: self.ejecutar_recuperacion(cid),
                color_fondo="#d4ac0d",
                color_hover="#b9770e",
                ancho=220
            ).pack(pady=(0, 14))

        self.lbl_titulo = nuevo_label(frame_centro, "Abrir caja nueva", fuente=FUENTE_TITULOS)
        self.lbl_titulo.pack(pady=10)

        self.lbl_instruccion = nuevo_label(frame_centro, "Ingrese el valor efectivo inicial que se encuentra en la caja:")
        self.lbl_instruccion.pack(pady=8)

        self.entry_base = nueva_caja_texto(frame_centro, placeholder="Ej: 50000")
        self.entry_base.pack(pady=10)
        self.entry_base.bind("<Return>", self.ejecutar_apertura)
        self.entry_base.bind("<KeyRelease>", lambda event: self.formatear_entrada_moneda(self.entry_base))

        self.btn_abrir = nuevo_boton(
            frame_centro, 
            "Abrir caja", 
            comando=self.ejecutar_apertura, 
            color_fondo=COLOR_EXITO, 
            color_hover=COLOR_EXITO_HOVER
        )
        self.btn_abrir.pack(pady=15)

        self.lbl_mensaje = nuevo_label(frame_centro, "")
        self.lbl_mensaje.pack(pady=5)
        
        self.after(1, self.entry_base.focus)

    def ejecutar_recuperacion(self, caja_id):
        ventana_ppal = self.winfo_toplevel()
        nombre_usuario = getattr(ventana_ppal, 'usuario_actual', {}).get('nombre', 'Desconocido')

        exito, mensaje = recuperar_caja_incompleta(caja_id, nombre_usuario)
        if exito:
            self.verificar_estado_caja()
            ventana_ppal = self.winfo_toplevel()
            if hasattr(ventana_ppal, "actualizar_contador_notificaciones"):
                ventana_ppal.actualizar_contador_notificaciones()
        else:
            self.lbl_mensaje.configure(text=mensaje, text_color=COLOR_FALLO)

    def ejecutar_apertura(self, event=None):
        base_str = self.entry_base.get().replace(".", "").strip()
        if not base_str:
            self.lbl_mensaje.configure(text="Ingrese el efectivo actual en caja", text_color=COLOR_FALLO)
            return

        try:
            base_efectivo = float(base_str)
            if base_efectivo < 0:
                self.lbl_mensaje.configure(text="La base no puede ser negativa.", text_color=COLOR_FALLO)
                return

            ventana_ppal = self.winfo_toplevel()
            usuario_id = getattr(ventana_ppal, 'usuario_actual', {}).get('id')
            
            exito, mensaje = abrir_caja(base_efectivo, usuario_id=usuario_id)
            
            if exito:
                abrir_cajon_monedero()
                self.verificar_estado_caja()
                ventana_ppal = self.winfo_toplevel()
                if hasattr(ventana_ppal, "actualizar_contador_notificaciones"):
                    ventana_ppal.actualizar_contador_notificaciones()
                if hasattr(ventana_ppal, "actualizar_estado_boton_cajon"):
                    ventana_ppal.actualizar_estado_boton_cajon()
            else:
                self.lbl_mensaje.configure(text=mensaje, text_color=COLOR_FALLO)

        except ValueError:
            self.lbl_mensaje.configure(text="Ingrese un monto numérico válido.", text_color=COLOR_FALLO)

    # --- MENÚ VENTAS ---
    def mostrar_pantalla_ventas(self, caja_activa):

        self.caja_activa_id = caja_activa.id

        self.frame_principal.grid_columnconfigure(0, weight=3, uniform="grupo1")
        self.frame_principal.grid_columnconfigure(1, weight=1, uniform="grupo1")
        self.frame_principal.grid_rowconfigure(0, weight=1)

        # --- FRAMES PRINCIPALES ---
        frame_izquierdo = nuevo_frame(self.frame_principal)
        frame_izquierdo.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        frame_derecho = nuevo_frame(self.frame_principal, color_fondo="#2b2b2b")
        frame_derecho.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        
        # --- PANEL DERECHO ---
        frame_derecho.grid_rowconfigure(1, weight=1)
        frame_derecho.grid_columnconfigure(0, weight=1)
        
        frame_busqueda = nuevo_frame(frame_izquierdo)
        frame_busqueda.pack(fill="x", pady=(0, 10))
        
        self.frame_carrito = nuevo_frame(frame_izquierdo, color_fondo="#202020")
        self.frame_carrito.pack(fill="both", expand=True)
        
        # --- 1. CONTENEDOR SUPERIOR FIJO (Acciones) ---
        frame_acciones = nuevo_frame(frame_derecho, color_fondo="transparent")
        frame_acciones.grid(row=0, column=0, sticky="nsew", pady=(5, 0))
        
        # --- 2. CONTENEDOR CENTRAL FLEXIBLE (Recibo) ---
        frame_recibo_container = nuevo_frame(frame_derecho, color_fondo="transparent")
        frame_recibo_container.grid(row=1, column=0, sticky="nsew", padx=10, pady=5)
        
        # --- 3. CONTENEDOR INFERIOR FIJO ---
        frame_inferior = nuevo_frame(frame_derecho, color_fondo="transparent")
        frame_inferior.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        
        # --- BÚSQUEDA Y AGREGAR AL CARRITO ---
        self.entry_buscar_prod = nueva_caja_texto(frame_busqueda, placeholder=PLACEHOLDER_BUSQUEDA)
        self.entry_buscar_prod.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.btn_agregar = nuevo_boton(frame_busqueda, "Agregar", self.agregar_al_carrito)
        self.btn_agregar.pack(side="right")

        self.entry_buscar_prod.bind("<Return>", self.agregar_al_carrito)
        self.after(5, self.entry_buscar_prod.focus_set)

        # --- AUTOCOMPLETADO ---
        self.autocompletado = PanelAutocompletado(self.entry_buscar_prod, frame_izquierdo, self.frame_carrito, self.resultado_autocompletado)

        # --- TEXTO Y BOTONES PANEL DERECHO ---
        self.lbl_texto_total = nuevo_label(frame_acciones, "Total:", fuente=FUENTE_TITULOS)
        self.lbl_texto_total.pack(pady=(10, 0))
        
        self.lbl_valor_total = nuevo_label(frame_acciones, "$0", fuente=("Arial", 30, "bold"), color_texto=COLOR_EXITO)
        self.lbl_valor_total.pack(pady=(0, 10))

        self.btn_abrir_cobro = nuevo_boton(
            frame_acciones, 
            "Cobrar Venta (F12)", 
            comando=self.abrir_modal_cobro,
            color_fondo=COLOR_EXITO,
            color_hover=COLOR_EXITO_HOVER
        )
        self.btn_abrir_cobro.pack(fill="x", padx=15, pady=3, ipady=3)
        self.winfo_toplevel().bind("<F12>", lambda event: self.abrir_modal_cobro())

        self.btn_guardar = nuevo_boton(
            frame_acciones, 
            "Guardar Venta (F11)", 
            comando=self.abrir_modal_guardar,
            color_fondo="#d4ac0d", 
            color_hover="#b9770e"
        )
        self.btn_guardar.pack(fill="x", padx=15, pady=3, ipady=3)
        self.winfo_toplevel().bind("<F11>", lambda event: self.abrir_modal_guardar())
        
        self.btn_ver_guardadas = nuevo_boton(
            frame_acciones, 
            "Ver Ventas Guardadas", 
            comando=self.abrir_modal_ver_guardadas,
            color_fondo="#db4e17", 
            color_hover="#922F10"
        )
        self.btn_ver_guardadas.pack(fill="x", padx=15, pady=3, ipady=3)

        self.btn_gastos = nuevo_boton(
            frame_acciones, 
            "Registrar Gasto Rápido", 
            comando=self.abrir_modal_gastos,
            color_fondo="#5e17eb", 
            color_hover="#4a11c0"
        )
        self.btn_gastos.pack(fill="x", padx=15, pady=3, ipady=3)

        # --- BOTÓN CERRAR CAJA ---
        self.btn_cerrar_caja = nuevo_boton(
            frame_inferior, 
            "Cerrar Caja", 
            comando=self.confirmar_cierre_caja,
            color_fondo=COLOR_FALLO,
            color_hover=COLOR_FALLO_HOVER
        )
        self.btn_cerrar_caja.pack(fill="x", padx=15, pady=5, ipady=5)
        
        # --- INICIALIZACIÓN CARRITO ---
        self.panel_carrito = PanelCarrito(self.frame_carrito, self.lbl_valor_total, self.entry_buscar_prod)
        self.panel_carrito.btn_ver_guardadas = self.btn_ver_guardadas
        ventana_ppal = self.winfo_toplevel()
        if hasattr(ventana_ppal, 'carrito_guardado') and ventana_ppal.carrito_guardado:
            self.panel_carrito.items = list(ventana_ppal.carrito_guardado)
            ventana_ppal.carrito_guardado = []
        self.panel_carrito.actualizar_ui()
        
        # --- INICIALIZACIÓN GESTOR DEL MINI RECIBO ---
        self.panel_recibo = PanelRecibo(frame_recibo_container)
        if getattr(ventana_ppal, 'ultimo_recibo_guardado', None):
            rec = ventana_ppal.ultimo_recibo_guardado
            self.panel_recibo.actualizar_recibo(
                items=rec["items"],
                total=rec["total"],
                metodo_pago=rec["metodo_pago"],
                entregado=rec["entregado"],
                vueltas=rec["vueltas"],
                cliente=rec["cliente"],
                fecha_personalizada=rec["fecha"]
            )
        
        self.actualizar_contador_guardadas()

    # --- POP-UP COBRO ---
    def abrir_modal_cobro(self):
        if not hasattr(self, 'panel_carrito') or not self.panel_carrito.items:
            self.lbl_valor_total.configure(text="¡Vacío!", text_color=COLOR_FALLO)
            self.after(1500, lambda: self.lbl_valor_total.winfo_exists() and self.lbl_valor_total.configure(text="$0", text_color=COLOR_EXITO))
            return
        
        total_actual = self.lbl_valor_total.cget("text")
        ModalCobro(self, total_actual, self.procesar_cobro)

    # --- POP-UP GUARDAR ---
    def abrir_modal_guardar(self):
        """Abre el modal personalizado para guardar ventas pendientes"""
        if not hasattr(self, 'panel_carrito') or not self.panel_carrito.items:
            self.lbl_valor_total.configure(text="¡Vacío!", text_color=COLOR_FALLO)
            self.after(1500, lambda: self.lbl_valor_total.winfo_exists() and self.lbl_valor_total.configure(text="$0", text_color=COLOR_EXITO))
            return
        
        ModalGuardar(self, self.procesar_guardar)

    def procesar_guardar(self, referencia, modal_referencia):
        """Envía los datos al BLL y muestra el éxito en la UI."""
        origen = getattr(self, 'venta_guardada_origen', None)
        if origen:
            eliminar_venta_pendiente(origen["id"])
            self.venta_guardada_origen = None

        exito, mensaje = registrar_venta(
            carrito=self.panel_carrito.items,
            metodo_pago="Pendiente",
            caja_id=self.caja_activa_id,
            nombre_cliente=referencia,
            pagado=False
        )

        if exito:
            self.panel_carrito.vaciar()
            if hasattr(self.winfo_toplevel(), 'carrito_guardado'):
                self.winfo_toplevel().carrito_guardado = []
            modal_referencia.cerrar_modal()
            self.actualizar_contador_guardadas()
            self._mostrar_aviso_entry(f"¡Guardado!, referencia: {referencia}", COLOR_EXITO, ms=2000)

            ventana_ppal = self.winfo_toplevel()
            if hasattr(ventana_ppal, "actualizar_contador_notificaciones"):
                ventana_ppal.actualizar_contador_notificaciones()
        else:
            modal_referencia.lbl_error.configure(text=mensaje)

    # --- POP-UP GASTOS ---
    def abrir_modal_gastos(self):
        from ui.modales.modal_gasto import ModalGasto
        ModalGasto(self, self.caja_activa_id, self.confirmar_gasto)
        
    def confirmar_gasto(self, exito, mensaje):
        ventana_ppal = self.winfo_toplevel()
        if exito:
            self._mostrar_aviso_entry("¡Gasto registrado en caja!", COLOR_EXITO, ms=2000)
            if hasattr(ventana_ppal, "actualizar_contador_notificaciones"):
                ventana_ppal.actualizar_contador_notificaciones()
        else:
            self._mostrar_aviso_entry("Error al registrar gasto", COLOR_FALLO, ms=2000)

    # --- POP-UP PEDIDOS GUARDADOS ---
    def abrir_modal_ver_guardadas(self):
        from ui.modales.modal_ventas_guardadas import ModalVentasGuardadas
        if getattr(self, 'venta_guardada_origen', None) and not self.panel_carrito.items:
            self.venta_guardada_origen = None

        ventas_pendientes = obtener_ventas_pendientes()
        origen = getattr(self, 'venta_guardada_origen', None)
        if origen:
            ventas_pendientes = [v for v in ventas_pendientes if v["id"] != origen["id"]]

        ModalVentasGuardadas(self, ventas_pendientes, self.recuperar_venta, self.eliminar_venta_guardada)

    def recuperar_venta(self, venta):
        self.panel_carrito.vaciar()
        self.panel_carrito.cargar_items(venta["items"])
        self.cliente_actual = venta["cliente"]
        self.venta_guardada_origen = {
            "id": venta["id"],
            "cliente": venta["cliente"],
            "fecha_solo": venta.get("fecha_solo", venta["fecha"].split(" ")[0].replace("/", "-"))
        }
        self.actualizar_contador_guardadas()
        self._mostrar_aviso_entry(f"¡Pedido de {venta['cliente']} recuperado!", COLOR_EXITO, ms=2000)

    def eliminar_venta_guardada(self, venta_id):
        from bll.gestor_ventas import registrar_perdida_venta_guardada
        exito, _ = registrar_perdida_venta_guardada(venta_id, self.caja_activa_id)
        ventana_ppal = self.winfo_toplevel()
        if exito:
            self._mostrar_aviso_entry("¡Pedido eliminado y registrado como pérdida!", "#d4ac0d", ms=2000)
            self.actualizar_contador_guardadas()
            if hasattr(ventana_ppal, "actualizar_contador_notificaciones"):
                ventana_ppal.actualizar_contador_notificaciones()
        else:
            self._mostrar_aviso_entry("Error al registrar pérdida", COLOR_FALLO, ms=2000)

    # --- POP-UP CIERRE CAJA ---
    def confirmar_cierre_caja(self):
        if hasattr(self, 'panel_carrito') and self.panel_carrito.items:
            self._mostrar_aviso_entry("¡Vacíe o guarde el carrito antes de cerrar!", COLOR_FALLO, ms=2500)
            return
        abrir_cajon_monedero()
        ModalCierreCaja(self, self.caja_activa_id, self.ejecutar_cierre)
    
    def ejecutar_cierre(self, efectivo_fisico, diferencia):
        from bll.gestor_caja import cerrar_caja_definitiva
        exito, mensaje = cerrar_caja_definitiva(self.caja_activa_id, efectivo_fisico, diferencia)
        
        if exito:
            self.verificar_estado_caja()
            ventana_ppal = self.winfo_toplevel()
            ventana_ppal.ultimo_recibo_guardado = None
            if hasattr(ventana_ppal, "actualizar_contador_notificaciones"):
                ventana_ppal.actualizar_contador_notificaciones()
            if hasattr(ventana_ppal, "actualizar_estado_boton_cajon"):
                ventana_ppal.actualizar_estado_boton_cajon()
        else:
            print(f"Error al cerrar: {mensaje}")

    # --- CARRITO DE COMPRAS ---
    def agregar_al_carrito(self, event=None):
        if self.autocompletado.procesar_enter():
            return

        criterio = self.entry_buscar_prod.get().strip()
        if not criterio:
            return

        cantidad = 1
        if "*" in criterio:
            partes = criterio.split("*", 1)
            if partes[0].isdigit():
                cantidad = int(partes[0])
                if cantidad <= 0:
                    cantidad = 1
                criterio = partes[1].strip()

        producto = buscar_producto_por_codigo(criterio)
        if not producto:
            resultados = buscar_productos_por_nombre(criterio)
            if resultados:
                producto = next((p for p in resultados if p['nombre'].lower() == criterio.lower()), resultados[0])

        self.procesar_agregado(producto, cantidad, criterio_original=criterio)

    def procesar_cobro(self, metodo_pago, modal_referencia, entregado=0, vueltas=0):
        """Envía los items guardados en el gestor al BLL y muestra las vueltas."""
        items_carrito = self.panel_carrito.items
        if not items_carrito:
            return

        total_venta = sum(item['subtotal'] for item in items_carrito)
        origen = getattr(self, 'venta_guardada_origen', None)

        ventana_ppal = self.winfo_toplevel()
        cajero_nombre = (getattr(ventana_ppal, 'usuario_actual', {}) or {}).get('nombre', '')
        cliente_venta = getattr(self, 'cliente_actual', None)

        exito, mensaje = registrar_venta(
            carrito=items_carrito, 
            metodo_pago=metodo_pago, 
            caja_id=self.caja_activa_id,
            venta_guardada_origen=origen,
            datos_ticket={
                "cajero": cajero_nombre,
                "entregado": entregado,
                "vueltas": vueltas,
                "cliente": cliente_venta
            }
        )

        if exito:
            self.panel_recibo.actualizar_recibo(
                items=items_carrito,
                total=total_venta,
                metodo_pago=metodo_pago,
                entregado=entregado,
                vueltas=vueltas,
                cliente=cliente_venta
            )

            if self.panel_recibo.ultima_venta_impresa:
                ventana_ppal.ultimo_recibo_guardado = dict(self.panel_recibo.ultima_venta_impresa)

            self.panel_carrito.vaciar()
            if hasattr(self.winfo_toplevel(), 'carrito_guardado'):
                self.winfo_toplevel().carrito_guardado = []
            modal_referencia.cerrar_modal()
            
            if hasattr(self, 'cliente_actual'):
                del self.cliente_actual
            self.venta_guardada_origen = None

            self._mostrar_aviso_entry("¡Venta Exitosa!", COLOR_EXITO, ms=2000)

            if hasattr(ventana_ppal, "actualizar_contador_notificaciones"):
                ventana_ppal.actualizar_contador_notificaciones()
        else:
            print(mensaje)

    def actualizar_contador_guardadas(self):
        """Consulta la base de datos y actualiza el número en el botón."""
        if getattr(self, 'venta_guardada_origen', None) and not self.panel_carrito.items:
            self.venta_guardada_origen = None

        pendientes = obtener_ventas_pendientes()
        origen = getattr(self, 'venta_guardada_origen', None)
        if origen:
            pendientes = [v for v in pendientes if v["id"] != origen["id"]]

        self.btn_ver_guardadas.configure(text=f"Ver Ventas Guardadas ({len(pendientes)})")

    def resultado_autocompletado(self, producto):
        """Se activa cuando el componente flotante selecciona un producto."""
        criterio = self.entry_buscar_prod.get().strip()
        cantidad = 1

        if "*" in criterio:
            partes = criterio.split("*", 1)
            if partes[0].isdigit():
                cantidad = int(partes[0])
                if cantidad <= 0:
                    cantidad = 1
                criterio = partes[1].strip()

        self.procesar_agregado(producto, cantidad, criterio_original=criterio)
        
    def _abrir_agregar_manual_con_codigo(self, codigo):
        self._cancelar_timer_placeholder()
        ventana_ppal = self.winfo_toplevel()
        rol = (getattr(ventana_ppal, "usuario_actual", {}) or {}).get("rol")
        if rol != "Administrador":
            self._mostrar_aviso_entry("¡Producto no encontrado!", COLOR_FALLO, ms=1800, devolver_foco=True)
            return

        if hasattr(ventana_ppal, "mostrar_agregar"):
            ventana_ppal.mostrar_agregar()
            vista_add = getattr(ventana_ppal, "vista_actual", None)
            if vista_add and hasattr(vista_add, "entry_codigo"):
                vista_add.entry_codigo.delete(0, "end")
                vista_add.entry_codigo.insert(0, codigo)
                vista_add.entry_nombre.focus_set()


    def _agregar_producto_recien_creado(self, producto, cantidad):
        if producto:
            self.panel_carrito.agregar_producto(producto, cantidad=cantidad)
            self._cancelar_timer_placeholder()
            self.entry_buscar_prod.configure(placeholder_text=PLACEHOLDER_BUSQUEDA, placeholder_text_color="gray")
            self.entry_buscar_prod.delete(0, "end")
            self.entry_buscar_prod.focus_set()
            ventana_ppal = self.winfo_toplevel()
            if hasattr(ventana_ppal, "actualizar_contador_notificaciones"):
                ventana_ppal.actualizar_contador_notificaciones()

    def procesar_agregado(self, producto, cantidad, criterio_original=None):
        """Valida el producto y lo envía al carrito de compras o abre el modal API si no existe."""
        if producto:
            if not producto.get('activo', True):
                self._mostrar_aviso_entry("¡Producto inhabilitado!", "#d4ac0d", ms=1800, devolver_foco=True)
                return

            self._cancelar_timer_placeholder()
            self.entry_buscar_prod.configure(placeholder_text=PLACEHOLDER_BUSQUEDA, placeholder_text_color="gray")
            self.panel_carrito.agregar_producto(producto, cantidad=cantidad)
            self.entry_buscar_prod.delete(0, 'end')
            self.entry_buscar_prod.focus_set()
        else:
            criterio = (criterio_original if criterio_original is not None else self.entry_buscar_prod.get()).strip()
            if "*" in criterio:
                criterio = criterio.split("*", 1)[1].strip()

            self.entry_buscar_prod.delete(0, 'end')

            if criterio.isdigit():
                if HABILITAR_API_PRODUCTOS:
                    self.entry_buscar_prod.focus_set()
                    from ui.modales.modal_busqueda_open_food_facts import ModalBusquedaAPI
                    ModalBusquedaAPI(
                        self,
                        codigo_barras=criterio,
                        cantidad=cantidad,
                        on_agregar_manual=self._abrir_agregar_manual_con_codigo,
                        on_producto_creado=self._agregar_producto_recien_creado
                    )
                else:
                    self._abrir_agregar_manual_con_codigo(criterio)
            else:
                self._mostrar_aviso_entry("¡Producto no encontrado!", COLOR_FALLO, ms=1800, devolver_foco=True)

    # --- DESHABILITADOR DE ATAJOS ---
    def destroy(self):
        """Se ejecuta al cambiar de vista. Limpia timers y atajos de teclado globales."""
        self._cancelar_timer_placeholder()
        try:
            self.winfo_toplevel().unbind("<F12>")
            self.winfo_toplevel().unbind("<F11>")
        except Exception:
            pass
        super().destroy()
