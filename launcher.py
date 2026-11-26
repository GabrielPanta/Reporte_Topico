import os
import sys

# Evitar excepciones de print() cuando se ejecuta empaquetado sin consola (console=False)
if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w', encoding='utf-8')
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w', encoding='utf-8')

import webbrowser
import socket
import threading
import time
import json
import datetime
import decimal
import urllib.parse
from http.server import SimpleHTTPRequestHandler, HTTPServer, ThreadingHTTPServer

# Configuración de Base de Datos por defecto (SQL Server)
DEFAULT_SQL_CONFIG = {
    'driver': '{SQL Server}',
    'server': 'vfstbd01',
    'database': 'bsis_rem_afr',
    'uid': 'gpanta',
    'pwd': 'Pantagabriel#98',
    'wsid': 'VFRPTS03',
    'trusted_connection': 'yes'
}

# Catálogo oficial de Empresas
EMPRESAS_MAP = {
    1: 'SOCIEDAD AGRICOLA EL PORVENIR S.A.',
    2: 'EL DURAZNO',
    3: 'LOS PARRONES',
    4: 'QUILAMUTA',
    5: 'INVERSIONES RVD LIMITADA',
    7: 'AGRICOLA PILARES VERDES SPA',
    8: 'SOC. EXPORTADORA VERFRUT SPA',
    9: 'SOCIEDAD AGRÍCOLA RAPEL S. A. C.',
    11: 'INMOBILIARIA FARALEUFU LIMITADA',
    12: 'ALGARROBOS PIURA SAC',
    14: 'SOCIEDAD EXPORTADORA VERFRUT S. A. C.',
    16: 'AGRICOLA PJM LIMITADA',
    17: 'AGRICOLA VERCELING CHILE LIMITADA',
    19: 'AGRICOLA EL PEÑASCO SPA',
    20: 'SKY WINGS SPA',
    21: 'AGRICOLA EL REMANSO LTDA',
    22: 'BODEGAS LOS LIRIOS SPA',
    23: 'AGRICOLA AVANTI S.A.C.',
    31: 'BOMAREA S.R.L',
    32: 'INVERSIONES MOSQUETA S.A.C.',
    33: 'INVERSIONES PIRONA S.A.C.',
    34: 'INVERSIONES LEFKADA S.A.C.',
    35: 'INVERSIONES HEFEI S.A.C.'
}

def parse_id_empresas(param_val, default=14):
    """Parsea uno o varios IDs de empresa separados por coma o lista."""
    if not param_val:
        return [default]
    if isinstance(param_val, (list, tuple)):
        param_val = ','.join(str(x) for x in param_val)
    ids = []
    for part in str(param_val).split(','):
        part = part.strip()
        if part.isdigit():
            val = int(part)
            if val not in ids:
                ids.append(val)
    return ids or [default]


def get_config_file_path():
    """Obtiene la ruta persistente del archivo sql_config.json junto al ejecutable o script."""
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, 'sql_config.json')

def load_sql_config():
    """Carga la configuración desde sql_config.json o crea el archivo con los valores por defecto."""
    config = dict(DEFAULT_SQL_CONFIG)
    config_path = get_config_file_path()
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                saved = json.load(f)
                if isinstance(saved, dict):
                    for k in DEFAULT_SQL_CONFIG.keys():
                        if k in saved and saved[k] is not None:
                            config[k] = str(saved[k])
        except Exception as e:
            print(f"Advertencia al leer {config_path}: {e}")
    else:
        try:
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"Advertencia al crear {config_path}: {e}")
    return config

def save_sql_config(new_config):
    """Guarda la nueva configuración de SQL Server en memoria y en el archivo JSON."""
    global SQL_CONFIG
    config_path = get_config_file_path()
    if isinstance(new_config, dict):
        for k in ['driver', 'server', 'database', 'uid', 'pwd', 'wsid', 'trusted_connection']:
            if k in new_config and new_config[k] is not None:
                SQL_CONFIG[k] = str(new_config[k]).strip()
    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(SQL_CONFIG, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"Error al escribir {config_path}: {e}")
    return SQL_CONFIG

# Cargar configuración activa
SQL_CONFIG = load_sql_config()

def get_connection_string(config=None, force_trusted=False):
    cfg = config or SQL_CONFIG
    driver = cfg.get('driver', '{SQL Server}')
    server = cfg.get('server', 'vfstbd01')
    database = cfg.get('database', 'bsis_rem_afr')
    uid = cfg.get('uid', 'gpanta')
    pwd = cfg.get('pwd', '')
    wsid = cfg.get('wsid', '')
    trusted = cfg.get('trusted_connection', '')

    if force_trusted or str(trusted).lower() in ('yes', 'true', '1') or not pwd:
        return (
            f"DRIVER={driver};"
            f"SERVER={server};"
            f"DATABASE={database};"
            f"Trusted_Connection=yes;"
            f"WSID={wsid};"
        )
    return (
        f"DRIVER={driver};"
        f"SERVER={server};"
        f"DATABASE={database};"
        f"UID={uid};"
        f"PWD={pwd};"
        f"WSID={wsid};"
    )

def get_sql_connection(config=None, timeout=60):
    """
    Obtiene una conexión activa a SQL Server.
    Prueba primero la autenticación configurada y si falla con error de login (18456),
    reintenta automáticamente con Autenticación Integrada de Windows (Trusted_Connection=yes).
    """
    import pyodbc
    cfg = config or SQL_CONFIG
    trusted = str(cfg.get('trusted_connection', '')).lower() in ('yes', 'true', '1')
    conn = None
    if trusted:
        conn = pyodbc.connect(get_connection_string(cfg, force_trusted=True), timeout=timeout)
    else:
        try:
            conn = pyodbc.connect(get_connection_string(cfg, force_trusted=False), timeout=timeout)
        except Exception as e_sql:
            try:
                conn = pyodbc.connect(get_connection_string(cfg, force_trusted=True), timeout=timeout)
            except Exception:
                raise e_sql
    if conn:
        try:
            conn.timeout = 120
        except Exception:
            pass
    return conn

def get_resource_path(relative_path):
    """Obtiene la ruta absoluta del recurso, ya sea en desarrollo o empaquetado."""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath(os.path.dirname(__file__)), relative_path)

def json_serial(obj):
    """Serializador para objetos no estándar en JSON (fechas, decimales)."""
    if isinstance(obj, (datetime.datetime, datetime.date)):
        return obj.isoformat()
    if isinstance(obj, datetime.time):
        return obj.strftime('%H:%M:%S')
    if isinstance(obj, decimal.Decimal):
        return float(obj)
    if isinstance(obj, bytes):
        return obj.decode('utf-8', errors='replace')
    return str(obj)

def ask_save_as_path(default_filename="Consolidado.xlsx", initial_dir=None):
    """Muestra el diálogo nativo de Windows Guardar Como para elegir la ruta de destino."""
    if not initial_dir:
        initial_dir = os.path.join(os.path.expanduser('~'), 'Downloads')
        if not os.path.exists(initial_dir):
            initial_dir = os.path.join(os.path.expanduser('~'), 'Desktop')

    # Método 1: Diálogo nativo vía Tkinter (rápido, soporta UTF-8 y modal sobre ventana)
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        root.focus_force()
        chosen = filedialog.asksaveasfilename(
            parent=root,
            title="Guardar archivo Excel Consolidado",
            initialdir=initial_dir,
            initialfile=default_filename,
            defaultextension=".xlsx",
            filetypes=[("Archivos de Excel (*.xlsx)", "*.xlsx"), ("Todos los archivos (*.*)", "*.*")]
        )
        root.destroy()
        if chosen:
            return os.path.normpath(chosen)
        return ""  # El usuario canceló la selección
    except Exception:
        pass

    # Método 2: Diálogo nativo vía PowerShell System.Windows.Forms
    try:
        import subprocess
        escaped_file = default_filename.replace("'", "''")
        escaped_dir = initial_dir.replace("'", "''")
        ps_cmd = f"""
        [System.Reflection.Assembly]::LoadWithPartialName('System.Windows.Forms') | Out-Null
        $dlg = New-Object System.Windows.Forms.SaveFileDialog
        $dlg.Title = 'Guardar archivo Excel Consolidado'
        $dlg.Filter = 'Archivos de Excel (*.xlsx)|*.xlsx|Todos los archivos (*.*)|*.*'
        $dlg.FileName = '{escaped_file}'
        $dlg.InitialDirectory = '{escaped_dir}'
        $dlg.RestoreDirectory = $true
        if ($dlg.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {{
            Write-Output $dlg.FileName
        }}
        """
        proc = subprocess.run(
            ['powershell', '-NoProfile', '-NonInteractive', '-Command', ps_cmd],
            capture_output=True,
            text=True
        )
        output = proc.stdout.strip()
        if output:
            return os.path.normpath(output)
        return ""  # Usuario canceló
    except Exception:
        pass

    # Si todo falla, devolver la ruta por defecto
    return os.path.normpath(os.path.join(initial_dir, default_filename))

class CustomHTTPHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        directory = get_resource_path('')
        super().__init__(*args, directory=directory, **kwargs)

    def log_message(self, format, *args):
        # Silenciar logs regulares en consola
        pass

    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path

        if path == '/api/trabajadores':
            self.handle_api_trabajadores(parsed_url.query)
        elif path == '/api/ultimo-dia':
            self.handle_api_ultimo_dia(parsed_url.query)
        elif path == '/api/marcaciones':
            self.handle_api_marcaciones(parsed_url.query)
        elif path == '/api/buses':
            self.handle_api_buses(parsed_url.query)
        elif path == '/api/cuadrillas':
            self.handle_api_cuadrillas(parsed_url.query)
        elif path == '/api/cuarteles':
            self.handle_api_cuarteles(parsed_url.query)
        elif path == '/api/zonas':
            self.handle_api_zonas(parsed_url.query)
        elif path == '/api/test-sql':
            self.handle_api_test_sql()
        elif path == '/api/sql-config':
            self.handle_api_get_sql_config()
        else:
            super().do_GET()

    def do_POST(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path

        if path == '/api/save-excel':
            self.handle_api_save_excel()
        elif path == '/api/open-file':
            self.handle_api_open_file()
        elif path == '/api/open-folder':
            self.handle_api_open_folder()
        elif path == '/api/select-save-path':
            self.handle_api_select_save_path()
        elif path == '/api/test-sql':
            self.handle_api_test_sql_post()
        elif path == '/api/sql-config':
            self.handle_api_save_sql_config()
        elif path == '/api/tareo-inasistencias':
            self.handle_api_tareo_inasistencias()
        else:
            self.send_json_response(404, {'success': False, 'error': 'Endpoint no encontrado'})

    def handle_api_save_excel(self):
        """Guarda el archivo Excel generado en la ruta seleccionada y permite abrirlo directamente."""
        try:
            import base64
            content_length = int(self.headers.get('Content-Length', 0))
            post_body = self.rfile.read(content_length)
            payload = json.loads(post_body.decode('utf-8'))

            filename = payload.get('filename') or f"Consolidado_Trabajadores_{datetime.date.today().isoformat()}.xlsx"
            if not filename.lower().endswith('.xlsx') and not filename.lower().endswith('.csv'):
                filename += '.xlsx'

            base64_data = payload.get('base64', '')
            choose_location = bool(payload.get('choose_location', False))
            save_target = str(payload.get('save_target', 'dialog' if choose_location else 'downloads'))
            custom_path = payload.get('custom_path') or payload.get('path')
            auto_open = bool(payload.get('auto_open', False))

            downloads_dir = os.path.join(os.path.expanduser('~'), 'Downloads')
            if not os.path.exists(downloads_dir):
                downloads_dir = os.path.join(os.path.expanduser('~'), 'Descargas')
            if not os.path.exists(downloads_dir):
                downloads_dir = os.path.join(os.path.expanduser('~'), 'Desktop')

            desktop_dir = os.path.join(os.path.expanduser('~'), 'Desktop')
            if not os.path.exists(desktop_dir):
                desktop_dir = os.path.join(os.path.expanduser('~'), 'Escritorio')
            if not os.path.exists(desktop_dir):
                desktop_dir = downloads_dir

            file_path = None
            if custom_path and os.path.isabs(custom_path):
                file_path = os.path.normpath(custom_path)
            elif save_target == 'desktop':
                file_path = os.path.normpath(os.path.join(desktop_dir, filename))
            elif save_target == 'downloads':
                file_path = os.path.normpath(os.path.join(downloads_dir, filename))
            elif choose_location or save_target == 'dialog':
                target_dir = downloads_dir
                file_path = ask_save_as_path(filename, initial_dir=target_dir)
                if not file_path:  # El usuario canceló el diálogo
                    self.send_json_response(200, {
                        'success': False,
                        'cancelled': True,
                        'message': 'Guardado cancelado por el usuario.'
                    })
                    return
            else:
                file_path = os.path.normpath(os.path.join(downloads_dir, filename))

            # Asegurar directorio de destino
            parent_dir = os.path.dirname(file_path)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)

            # Escribir archivo binario
            file_bytes = base64.b64decode(base64_data)
            try:
                with open(file_path, 'wb') as f:
                    f.write(file_bytes)
            except PermissionError:
                self.send_json_response(409, {
                    'success': False,
                    'error': f"El archivo '{os.path.basename(file_path)}' parece estar abierto en Microsoft Excel. Por favor ciérralo antes de sobrescribirlo, o guárdalo con otro nombre."
                })
                return

            opened = False
            if auto_open:
                try:
                    os.startfile(file_path)
                    opened = True
                except Exception as e_open:
                    print(f"Aviso: No se pudo abrir automáticamente el archivo en Excel: {e_open}")

            self.send_json_response(200, {
                'success': True,
                'cancelled': False,
                'path': file_path,
                'filename': os.path.basename(file_path),
                'size': len(file_bytes),
                'opened': opened,
                'message': f"Archivo guardado exitosamente en: {file_path}"
            })
        except Exception as e:
            self.send_json_response(500, {
                'success': False,
                'error': f"Error al guardar archivo Excel: {str(e)}"
            })

    def handle_api_open_file(self):
        """Abre un archivo local en su aplicación predeterminada (Microsoft Excel)."""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            post_body = self.rfile.read(content_length)
            payload = json.loads(post_body.decode('utf-8'))
            file_path = payload.get('path', '')
            if file_path:
                file_path = os.path.normpath(file_path)
                if os.path.exists(file_path):
                    os.startfile(file_path)
                    self.send_json_response(200, {'success': True, 'message': 'Archivo abierto en Microsoft Excel'})
                    return
            self.send_json_response(404, {'success': False, 'error': 'Archivo no encontrado en el sistema'})
        except Exception as e:
            self.send_json_response(500, {'success': False, 'error': str(e)})

    def handle_api_open_folder(self):
        """Abre la carpeta contenedora en el Explorador de Windows y resalta el archivo."""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            post_body = self.rfile.read(content_length)
            payload = json.loads(post_body.decode('utf-8'))
            file_path = payload.get('path', '')
            if file_path:
                file_path = os.path.normpath(file_path)
                if os.path.exists(file_path):
                    import subprocess
                    subprocess.Popen(f'explorer /select,"{file_path}"')
                    self.send_json_response(200, {'success': True, 'message': 'Carpeta abierta'})
                    return
                elif os.path.isdir(os.path.dirname(file_path)):
                    os.startfile(os.path.dirname(file_path))
                    self.send_json_response(200, {'success': True, 'message': 'Carpeta abierta'})
                    return
            self.send_json_response(404, {'success': False, 'error': 'Ruta no encontrada'})
        except Exception as e:
            self.send_json_response(500, {'success': False, 'error': str(e)})

    def handle_api_select_save_path(self):
        """Permite que la interfaz solicite la selección previa de una ruta para guardar."""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            payload = {}
            if content_length > 0:
                post_body = self.rfile.read(content_length)
                try:
                    payload = json.loads(post_body.decode('utf-8'))
                except Exception:
                    payload = {}
            filename = payload.get('filename') or f"Consolidado_Trabajadores_{datetime.date.today().isoformat()}.xlsx"
            path = ask_save_as_path(filename)
            if path:
                self.send_json_response(200, {'success': True, 'path': path, 'cancelled': False})
            else:
                self.send_json_response(200, {'success': False, 'cancelled': True})
        except Exception as e:
            self.send_json_response(500, {'success': False, 'error': str(e)})

    def handle_api_get_sql_config(self):
        """Retorna la configuración actual de conexión a SQL Server."""
        try:
            self.send_json_response(200, {
                'success': True,
                'config': {
                    'driver': SQL_CONFIG.get('driver', '{SQL Server}'),
                    'server': SQL_CONFIG.get('server', 'vfstbd01'),
                    'database': SQL_CONFIG.get('database', 'bsis_rem_afr'),
                    'uid': SQL_CONFIG.get('uid', 'gpanta'),
                    'pwd': SQL_CONFIG.get('pwd', ''),
                    'wsid': SQL_CONFIG.get('wsid', 'VFRPTS03'),
                    'trusted_connection': SQL_CONFIG.get('trusted_connection', 'yes')
                },
                'config_path': get_config_file_path()
            })
        except Exception as e:
            self.send_json_response(500, {'success': False, 'error': str(e)})

    def handle_api_save_sql_config(self):
        """Guarda la nueva configuración enviada desde la interfaz."""
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            post_body = self.rfile.read(content_length)
            payload = json.loads(post_body.decode('utf-8'))

            if not isinstance(payload, dict):
                raise ValueError("El cuerpo debe ser un objeto JSON con los parámetros de conexión.")

            updated = save_sql_config(payload)
            self.send_json_response(200, {
                'success': True,
                'message': 'Configuración de base de datos guardada exitosamente.',
                'config': {
                    'driver': updated.get('driver'),
                    'server': updated.get('server'),
                    'database': updated.get('database'),
                    'uid': updated.get('uid'),
                    'pwd': updated.get('pwd'),
                    'wsid': updated.get('wsid'),
                    'trusted_connection': updated.get('trusted_connection', 'yes')
                }
            })
        except Exception as e:
            self.send_json_response(500, {
                'success': False,
                'error': f"Error al guardar configuración SQL: {str(e)}"
            })

    def handle_api_test_sql_post(self):
        """Prueba de conexión con parámetros opcionales enviados en el cuerpo POST."""
        try:
            import pyodbc
            content_length = int(self.headers.get('Content-Length', 0))
            payload = {}
            if content_length > 0:
                post_body = self.rfile.read(content_length)
                try:
                    payload = json.loads(post_body.decode('utf-8'))
                except Exception:
                    payload = {}

            test_cfg = dict(SQL_CONFIG)
            if isinstance(payload, dict) and payload:
                for k in ['driver', 'server', 'database', 'uid', 'pwd', 'wsid', 'trusted_connection']:
                    if k in payload and payload[k] is not None:
                        test_cfg[k] = str(payload[k]).strip()

            conn = get_sql_connection(test_cfg, timeout=8)
            conn.close()
            self.send_json_response(200, {
                'success': True,
                'message': f"¡Conexión exitosa al servidor {test_cfg['server']} (Base de datos: {test_cfg['database']}, Usuario: {test_cfg['uid']})!"
            })
        except Exception as e:
            self.send_json_response(500, {
                'success': False,
                'error': f"Error al conectar a SQL Server: {str(e)}"
            })

    def handle_api_test_sql(self):
        """Prueba de conexión con los parámetros guardados actualmente."""
        try:
            import pyodbc
            conn = get_sql_connection(timeout=8)
            conn.close()
            self.send_json_response(200, {
                'success': True,
                'message': f"Conexión exitosa al servidor {SQL_CONFIG['server']} ({SQL_CONFIG['database']})"
            })
        except Exception as e:
            self.send_json_response(500, {
                'success': False,
                'error': str(e)
            })

    def handle_api_trabajadores(self, query_str):
        """Consulta: SPC_FICHA_TRABAJADOR_SIN_DATOSSUELDOS (soporta multi-empresa)"""
        try:
            import pyodbc
        except ImportError:
            self.send_json_response(500, {'success': False, 'error': 'pyodbc no está instalado.'})
            return

        now = datetime.datetime.now()
        default_month = now.month
        default_year = now.year

        import calendar

        params = urllib.parse.parse_qs(query_str)
        id_empresas = parse_id_empresas(params.get('idEmpresa', [14]))
        activo = int(params.get('activo', [1])[0])
        mes = int(params.get('mes', [default_month])[0])
        anio = int(params.get('anio', [default_year])[0])

        # Validar y calcular último día exacto para el mes/año
        _, max_day = calendar.monthrange(anio, mes)
        raw_fechaini = params.get('fechaini', [None])[0]
        try:
            if raw_fechaini:
                parts = [int(p) for p in str(raw_fechaini).strip().split('/')]
                if len(parts) == 3:
                    f_day, f_month, f_year = parts[0], parts[1], parts[2]
                    _, f_max_day = calendar.monthrange(f_year, f_month)
                    valid_day = min(max(1, f_day), f_max_day)
                    fechaini = f"{valid_day:02d}/{f_month:02d}/{f_year}"
                else:
                    fechaini = f"{max_day:02d}/{mes:02d}/{anio}"
            else:
                fechaini = f"{max_day:02d}/{mes:02d}/{anio}"
        except Exception:
            fechaini = f"{max_day:02d}/{mes:02d}/{anio}"

        # Fecha de corte del reporte para filtro de finiquitos (por defecto hoy: incluye finiquitos >= fecha_reporte)
        report_date = now.date()
        raw_fecha_rep = params.get('fechaReporte', [None])[0]
        if raw_fecha_rep:
            s_rep = str(raw_fecha_rep).strip()[:10]
            for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%Y/%m/%d'):
                try:
                    report_date = datetime.datetime.strptime(s_rep, fmt).date()
                    break
                except ValueError:
                    pass

        def parse_finiquito_date(val):
            if not val:
                return None
            if isinstance(val, datetime.datetime):
                return val.date()
            if isinstance(val, datetime.date):
                return val
            s = str(val).strip()
            if not s or s.lower() in ('none', 'null', '-', '0', '(en blanco)'):
                return None
            for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%Y/%m/%d'):
                try:
                    return datetime.datetime.strptime(s[:10], fmt).date()
                except ValueError:
                    pass
            return None

        try:
            conn = get_sql_connection(timeout=120)
            cursor = conn.cursor()

            all_columns = ['Empresa']
            data = []
            seen_keys = set()

            for id_empresa in id_empresas:
                # Consultar dinámicamente el catálogo de Zonas para la empresa activa desde la tabla [Zona]
                zonas_emp_map = {}
                try:
                    cursor.execute("SELECT IdZona, Nombre FROM [Zona] WHERE IdEmpresa = ?", (id_empresa,))
                    for zr in cursor.fetchall():
                        zid = str(zr[0]).strip()
                        znom = str(zr[1]).strip()
                        import re
                        clean_z = re.sub(r'\s*\(\s*(?:JOR\s*)?[\d\.]+\s*\)', '', znom, flags=re.IGNORECASE).strip()
                        zonas_emp_map[zid] = clean_z or znom
                except Exception as ze:
                    print(f"Warning: No se pudo consultar tabla [Zona] para empresa {id_empresa}: {ze}")

                # Construir la lista completa de IDs de zona para consultar
                all_known_zids = set(zonas_emp_map.keys())
                for extra_id in range(0, 100):
                    all_known_zids.add(str(extra_id))
                for special_id in [121, 149, 153, 155, 156, 180, 181, 190, 241, 249, 253, 255, 280, 290, 755, 781, 790, 821, 840, 841, 848, 849, 850, 851, 852, 853, 854, 855, 856, 858, 870, 880, 881, 953]:
                    all_known_zids.add(str(special_id))

                zona_param = params.get('zona', [','.join(sorted(all_known_zids, key=lambda x: int(x) if x.isdigit() else 9999))])[0]

                sql = """
                EXEC SPC_FICHA_TRABAJADOR_SIN_DATOSSUELDOS 
                    @IdEmpresa = ?, 
                    @activo = ?, 
                    @mes = ?, 
                    @año = ?, 
                    @Zona = ?, 
                    @fechaini = ?
                """
                cursor.execute(sql, (id_empresa, activo, mes, anio, zona_param, fechaini))

                while cursor.description is None:
                    if not cursor.nextset():
                        break

                if not cursor.description:
                    continue

                columns = [col[0] for col in cursor.description]
                for col in columns:
                    if col not in all_columns:
                        all_columns.append(col)

                raw_rows = cursor.fetchall()
                raw_data = self._rows_to_dicts(columns, raw_rows)

                for item in raw_data:
                    rut = str(item.get('RutTrabajador', '')).strip()
                    dedupe_key = f"{rut}_{id_empresa}"
                    if not rut or dedupe_key in seen_keys:
                        continue

                    item['IdEmpresa'] = id_empresa
                    item['Empresa'] = EMPRESAS_MAP.get(id_empresa, f'EMPRESA {id_empresa}')

                    # Filtrar finiquitados anteriores a la fecha de reporte
                    # (Se incluyen trabajadores sin finiquito y aquellos con FechaFiniquito >= report_date)
                    fec_fin = item.get('FechaFiniquito')
                    fin_date = parse_finiquito_date(fec_fin)
                    causal_fin = item.get('Causal En Finiquito')
                    vig = str(item.get('Vigencia', '')).strip().lower()
                    vig_uc = str(item.get('Vigencia Ultimo Contrato', '')).strip().lower()
                    nro_fin = item.get('Nro de Finiquitados')

                    if fin_date is not None:
                        is_finiquitado = (fin_date < report_date)
                    else:
                        is_finiquitado = bool(
                            (causal_fin and str(causal_fin).strip() and str(causal_fin).strip() != 'None') or
                            vig == 'no' or
                            vig_uc == 'no' or
                            (nro_fin and str(nro_fin).strip() not in ('0', '', 'None'))
                        )

                    if is_finiquitado:
                        continue

                    # Formatear Zona Labores con el nombre real de la zona
                    raw_zl = str(item.get('Zona Labores', '')).strip()
                    if raw_zl and raw_zl in zonas_emp_map and not raw_zl.endswith(zonas_emp_map[raw_zl]):
                        item['Zona Labores'] = f"{raw_zl} {zonas_emp_map[raw_zl]}"

                    seen_keys.add(dedupe_key)
                    data.append(item)

            conn.close()

            self.send_json_response(200, {
                'success': True,
                'count': len(data),
                'headers': all_columns,
                'data': data,
                'source': f"SQL Server ({SQL_CONFIG['server']}/{SQL_CONFIG['database']})",
                'params': {'idEmpresa': ','.join(str(x) for x in id_empresas), 'activo': activo, 'mes': mes, 'anio': anio, 'fechaini': fechaini}
            })
        except Exception as e:
            self.send_json_response(500, {'success': False, 'error': f"Error en SPC_FICHA_TRABAJADOR_SIN_DATOSSUELDOS: {str(e)}"})

    def handle_api_ultimo_dia(self, query_str):
        """Consulta: SPC_BUSCA_ULTIMO_DIA_ACTIVIDAD_TRABAJADOR (soporta multi-empresa)"""
        try:
            import pyodbc
        except ImportError:
            self.send_json_response(500, {'success': False, 'error': 'pyodbc no está instalado.'})
            return

        now = datetime.datetime.now()
        params = urllib.parse.parse_qs(query_str)
        id_empresas = parse_id_empresas(params.get('idEmpresa', [14]))
        mes = int(params.get('mes', [now.month])[0])
        anio = int(params.get('anio', [now.year])[0])

        try:
            conn = get_sql_connection(timeout=120)
            cursor = conn.cursor()

            all_columns = []
            data = []

            for id_empresa in id_empresas:
                # Consultar Catálogo de Cuarteles (SPC_CUADRO_PREDIO_CUARTEL) para enriquecer códigos con descripción
                cuarteles_map = {}
                try:
                    cursor.execute("EXEC SPC_CUADRO_PREDIO_CUARTEL @IDEMPRESA = ?", (str(id_empresa),))
                    while cursor.description is None:
                        if not cursor.nextset():
                            break
                    if cursor.description:
                        c_cols = [c[0] for c in cursor.description]
                        c_rows = cursor.fetchall()
                        for cr in c_rows:
                            cd = dict(zip(c_cols, cr))
                            cod = str(cd.get('Cod.Cuartel') or '').strip().upper()
                            cuartel_desc = str(cd.get('Cuartel') or '').strip()
                            nombre_c = str(cd.get('Nombre Cuartel') or '').strip()
                            if cod:
                                cuarteles_map[cod] = cuartel_desc or f"{cod} {nombre_c}".strip()
                except Exception as ce:
                    print(f"Warning: No se pudo cargar SPC_CUADRO_PREDIO_CUARTEL para empresa {id_empresa}: {ce}")

                # Consultar dinámicamente el catálogo de Zonas para la empresa activa desde la tabla [Zona]
                zonas_emp_map = {}
                try:
                    cursor.execute("SELECT IdZona, Nombre FROM [Zona] WHERE IdEmpresa = ?", (id_empresa,))
                    for zr in cursor.fetchall():
                        zid = str(zr[0]).strip()
                        znom = str(zr[1]).strip()
                        import re
                        clean_z = re.sub(r'\s*\(\s*(?:JOR\s*)?[\d\.]+\s*\)', '', znom, flags=re.IGNORECASE).strip()
                        zonas_emp_map[zid] = clean_z or znom
                except Exception as ze:
                    print(f"Warning: No se pudo consultar tabla [Zona] para empresa {id_empresa}: {ze}")

                sql = "EXEC SPC_BUSCA_ULTIMO_DIA_ACTIVIDAD_TRABAJADOR @IDEMPRESA = ?, @MES = ?, @ANO = ?"
                cursor.execute(sql, (id_empresa, mes, anio))

                while cursor.description is None:
                    if not cursor.nextset():
                        break

                if not cursor.description:
                    continue

                columns = [col[0] for col in cursor.description]
                for col in columns:
                    if col not in all_columns:
                        all_columns.append(col)

                raw_rows = cursor.fetchall()
                raw_data = self._rows_to_dicts(columns, raw_rows)

                for item in raw_data:
                    item['IdEmpresa'] = id_empresa
                    item['Empresa'] = EMPRESAS_MAP.get(id_empresa, f'EMPRESA {id_empresa}')

                    # Formatear ZONA dinámicamente según la empresa seleccionada
                    if 'ZONA' in item and item['ZONA'] is not None:
                        raw_z = str(item['ZONA']).strip()
                        if raw_z in zonas_emp_map and not raw_z.endswith(zonas_emp_map[raw_z]):
                            item['ZONA'] = f"{raw_z} {zonas_emp_map[raw_z]}"

                    # Enriquecer CUARTEL/SECTOR con descripción completa de SPC_CUADRO_PREDIO_CUARTEL
                    for k in ['CUARTEL/SECTOR', 'Cuartel', 'CUARTEL', 'SubCentroCosto / Cuartel', 'Sector']:
                        if k in item and item[k]:
                            val_raw = str(item[k]).strip()
                            val_upper = val_raw.upper()
                            if val_upper in cuarteles_map:
                                item[k] = cuarteles_map[val_upper]
                            elif cuarteles_map:
                                import re
                                m = re.match(r'^([A-Z]+)0*(\d+)([A-Z]*)$', val_upper)
                                if m:
                                    prefix, num, suffix = m.groups()
                                    for cand in [f"{prefix}{int(num):04d}{suffix}", f"{prefix}{int(num):03d}{suffix}", f"{prefix}{int(num):02d}{suffix}", f"{prefix}{int(num)}{suffix}"]:
                                        if cand in cuarteles_map:
                                            item[k] = cuarteles_map[cand]
                                            break

                    data.append(item)

            conn.close()

            self.send_json_response(200, {
                'success': True,
                'count': len(data),
                'headers': all_columns,
                'data': data,
                'source': f"SQL Server ({SQL_CONFIG['server']}/{SQL_CONFIG['database']})",
                'params': {'idEmpresa': ','.join(str(x) for x in id_empresas), 'mes': mes, 'anio': anio}
            })
        except Exception as e:
            self.send_json_response(500, {'success': False, 'error': f"Error en SPC_BUSCA_ULTIMO_DIA_ACTIVIDAD_TRABAJADOR: {str(e)}"})

    def handle_api_marcaciones(self, query_str):
        """Consulta: SPC_LOGIN_MARCACIONES (soporta 1 día o rango de 3 días, multi-empresa)"""
        try:
            import pyodbc
        except ImportError:
            self.send_json_response(500, {'success': False, 'error': 'pyodbc no está instalado.'})
            return

        params = urllib.parse.parse_qs(query_str)
        fecha = params.get('fecha', [None])[0]
        fecha_desde = params.get('fechaDesde', [None])[0] or params.get('desde', [None])[0]
        fecha_hasta = params.get('fechaHasta', [None])[0] or params.get('hasta', [None])[0]
        sw_contrato = int(params.get('sw_contrato', [0])[0])
        id_empresas = parse_id_empresas(params.get('idEmpresa', [14]))
        dias = int(params.get('dias', [3])[0])

        # Calcular rango dinámico de 3 fechas hacia atrás
        now = datetime.datetime.now()
        if not fecha_hasta:
            if fecha:
                fecha_hasta = fecha
            else:
                fecha_hasta = f"{now.day:02d}/{now.month:02d}/{now.year}"

        if not fecha_desde:
            try:
                parts = [int(p) for p in fecha_hasta.split('/')]
                end_dt = datetime.date(parts[2], parts[1], parts[0])
                start_dt = end_dt - datetime.timedelta(days=dias - 1)
                fecha_desde = f"{start_dt.day:02d}/{start_dt.month:02d}/{start_dt.year}"
                fecha_hasta = f"{end_dt.day:02d}/{end_dt.month:02d}/{end_dt.year}"
            except Exception:
                start_dt = now - datetime.timedelta(days=dias - 1)
                fecha_desde = f"{start_dt.day:02d}/{start_dt.month:02d}/{start_dt.year}"
                fecha_hasta = f"{now.day:02d}/{now.month:02d}/{now.year}"

        try:
            conn = get_sql_connection(timeout=120)
            cursor = conn.cursor()

            all_columns = []
            data = []

            for id_empresa in id_empresas:
                sql = "EXEC SPC_LOGIN_MARCACIONES @Fecha = ?, @FechaHasta = ?, @sw_contrato = 0, @IdEmpresa = ?"
                cursor.execute(sql, (fecha_desde, fecha_hasta, id_empresa))

                while cursor.description is None:
                    if not cursor.nextset():
                        break

                if not cursor.description:
                    continue

                columns = [col[0] for col in cursor.description]
                for col in columns:
                    if col not in all_columns:
                        all_columns.append(col)

                raw_rows = cursor.fetchall()
                raw_data = self._rows_to_dicts(columns, raw_rows)
                for item in raw_data:
                    item['IdEmpresa'] = id_empresa
                    item['Empresa'] = EMPRESAS_MAP.get(id_empresa, f'EMPRESA {id_empresa}')
                    data.append(item)

            conn.close()

            self.send_json_response(200, {
                'success': True,
                'count': len(data),
                'headers': all_columns,
                'data': data,
                'source': f"SQL Server ({SQL_CONFIG['server']}/{SQL_CONFIG['database']})",
                'params': {'fechaDesde': fecha_desde, 'fechaHasta': fecha_hasta, 'sw_contrato': sw_contrato, 'idEmpresa': ','.join(str(x) for x in id_empresas), 'dias': dias}
            })
        except Exception as e:
            self.send_json_response(500, {'success': False, 'error': f"Error en SPC_LOGIN_MARCACIONES: {str(e)}"})

    def handle_api_buses(self, query_str):
        """Consulta: SPC_REGISTRO_RUTA (Buses y Rutas, soporta multi-empresa)"""
        try:
            import pyodbc
        except ImportError:
            self.send_json_response(500, {'success': False, 'error': 'pyodbc no está instalado.'})
            return

        params = urllib.parse.parse_qs(query_str)
        cod_pais = params.get('codPais', ['PE'])[0] or params.get('cod_pais', ['PE'])[0]
        now = datetime.datetime.now()
        d_15 = now - datetime.timedelta(days=15)
        default_desde = f"{d_15.day:02d}-{d_15.month:02d}-{d_15.year}"
        default_hasta = f"{now.day:02d}-{now.month:02d}-{now.year}"

        desde = params.get('desde', [default_desde])[0].replace('/', '-')
        hasta = params.get('hasta', [default_hasta])[0].replace('/', '-')

        raw_emp = params.get('idEmpresa', ['0'])[0]
        id_empresas = parse_id_empresas(raw_emp, default=0) if raw_emp and raw_emp != '0' else [0]

        try:
            conn = get_sql_connection(timeout=90)
            cursor = conn.cursor()

            all_columns = []
            data = []
            seen_rutas = set()

            for id_empresa in id_empresas:
                # Ejecutar SPC_REGISTRO_RUTA
                if id_empresa and id_empresa != 0:
                    sql = "EXEC SPC_REGISTRO_RUTA @COD_PAIS = ?, @DESDE = ?, @HASTA = ?, @IDEMPRESA = ?"
                    cursor.execute(sql, (cod_pais, desde, hasta, id_empresa))
                else:
                    sql = "EXEC SPC_REGISTRO_RUTA @COD_PAIS = ?, @DESDE = ?, @HASTA = ?"
                    cursor.execute(sql, (cod_pais, desde, hasta))

                while cursor.description is None:
                    if not cursor.nextset():
                        break

                if not cursor.description:
                    continue

                columns = [col[0] for col in cursor.description]
                for col in columns:
                    if col not in all_columns:
                        all_columns.append(col)

                raw_rows = cursor.fetchall()
                raw_data = self._rows_to_dicts(columns, raw_rows)
                for item in raw_data:
                    key = f"{item.get('Patente', '')}_{item.get('Descripcion Ruta', '')}_{item.get('Codigo Campo', '')}"
                    if key not in seen_rutas:
                        seen_rutas.add(key)
                        data.append(item)

            conn.close()

            self.send_json_response(200, {
                'success': True,
                'count': len(data),
                'headers': all_columns,
                'data': data,
                'source': f"SQL Server ({SQL_CONFIG['server']}/{SQL_CONFIG['database']}) - SPC_REGISTRO_RUTA",
                'params': {'codPais': cod_pais, 'desde': desde, 'hasta': hasta, 'idEmpresa': ','.join(str(x) for x in id_empresas)}
            })
        except Exception as e:
            self.send_json_response(500, {'success': False, 'error': f"Error en SPC_REGISTRO_RUTA: {str(e)}"})

    def handle_api_cuadrillas(self, query_str):
        """Consulta: SPC_DINAMICA_CUADRILLAS (soporta multi-empresa)"""
        try:
            import pyodbc
        except ImportError:
            self.send_json_response(500, {'success': False, 'error': 'pyodbc no está instalado.'})
            return

        params = urllib.parse.parse_qs(query_str)
        id_empresas = parse_id_empresas(params.get('idEmpresa', [14]))

        try:
            conn = get_sql_connection(timeout=90)
            cursor = conn.cursor()

            all_columns = []
            data = []
            seen_cuads = set()

            for id_empresa in id_empresas:
                sql = "EXEC SPC_DINAMICA_CUADRILLAS @EMPRESA = ?"
                cursor.execute(sql, (id_empresa,))

                while cursor.description is None:
                    if not cursor.nextset():
                        break

                if not cursor.description:
                    continue

                columns = [col[0] for col in cursor.description]
                for col in columns:
                    if col not in all_columns:
                        all_columns.append(col)

                raw_rows = cursor.fetchall()
                raw_data = self._rows_to_dicts(columns, raw_rows)
                for extra_col in ('IdEmpresa', 'Empresa'):
                    if extra_col not in all_columns:
                        all_columns.append(extra_col)
                for item in raw_data:
                    item['IdEmpresa'] = id_empresa
                    item['Empresa'] = EMPRESAS_MAP.get(id_empresa, f'EMPRESA {id_empresa}')
                    raw_cuad_id = next(
                        (item.get(k) for k in ('IDCUADRILLA', 'IdCuadrilla', 'idcuadrilla', 'id_cuadrilla') if k in item and item.get(k) is not None),
                        ''
                    )
                    c_id = f"{str(raw_cuad_id).strip()}_{id_empresa}"
                    if c_id not in seen_cuads:
                        seen_cuads.add(c_id)
                        data.append(item)

            conn.close()

            self.send_json_response(200, {
                'success': True,
                'count': len(data),
                'headers': all_columns,
                'data': data,
                'source': f"SQL Server ({SQL_CONFIG['server']}/{SQL_CONFIG['database']})"
            })
        except Exception as e:
            self.send_json_response(500, {'success': False, 'error': f"Error en SPC_DINAMICA_CUADRILLAS: {str(e)}"})

    def handle_api_cuarteles(self, query_str):
        """Consulta: SPC_CUADRO_PREDIO_CUARTEL (soporta multi-empresa)"""
        try:
            import pyodbc
        except ImportError:
            self.send_json_response(500, {'success': False, 'error': 'pyodbc no está instalado.'})
            return

        params = urllib.parse.parse_qs(query_str)
        id_empresas = parse_id_empresas(params.get('idEmpresa', [14]))

        try:
            conn = get_sql_connection(timeout=45)
            cursor = conn.cursor()

            all_columns = []
            data = []

            for id_empresa in id_empresas:
                sql = "EXEC SPC_CUADRO_PREDIO_CUARTEL @IDEMPRESA = ?"
                cursor.execute(sql, (str(id_empresa),))

                while cursor.description is None:
                    if not cursor.nextset():
                        break

                if not cursor.description:
                    continue

                columns = [col[0] for col in cursor.description]
                for col in columns:
                    if col not in all_columns:
                        all_columns.append(col)

                raw_rows = cursor.fetchall()
                raw_data = self._rows_to_dicts(columns, raw_rows)
                for item in raw_data:
                    item['IdEmpresa'] = id_empresa
                    item['Empresa'] = EMPRESAS_MAP.get(id_empresa, f'EMPRESA {id_empresa}')
                    data.append(item)

            conn.close()

            self.send_json_response(200, {
                'success': True,
                'count': len(data),
                'headers': all_columns,
                'data': data,
                'source': f"SQL Server ({SQL_CONFIG['server']}/{SQL_CONFIG['database']})"
            })
        except Exception as e:
            self.send_json_response(500, {'success': False, 'error': f"Error en SPC_CUADRO_PREDIO_CUARTEL: {str(e)}"})

    def handle_api_zonas(self, query_str):
        """Consulta catálogo de Zonas desde la tabla [Zona] según IdEmpresa (soporta multi-empresa)"""
        try:
            import pyodbc
        except ImportError:
            self.send_json_response(500, {'success': False, 'error': 'pyodbc no está instalado.'})
            return

        params = urllib.parse.parse_qs(query_str)
        id_empresas = parse_id_empresas(params.get('idEmpresa', [14]))

        try:
            conn = get_sql_connection(timeout=30)
            cursor = conn.cursor()

            all_columns = []
            data = []

            for id_empresa in id_empresas:
                cursor.execute("SELECT IdZona, IdEmpresa, Nombre, COD_CENTROCOSTO, NOM_CENTROCOSTO FROM [Zona] WHERE IdEmpresa = ? ORDER BY IdZona", (id_empresa,))

                columns = [col[0] for col in cursor.description]
                for col in columns:
                    if col not in all_columns:
                        all_columns.append(col)

                raw_rows = cursor.fetchall()
                raw_data = self._rows_to_dicts(columns, raw_rows)
                for item in raw_data:
                    item['Empresa'] = EMPRESAS_MAP.get(id_empresa, f'EMPRESA {id_empresa}')
                    data.append(item)

            conn.close()

            self.send_json_response(200, {
                'success': True,
                'count': len(data),
                'headers': all_columns,
                'data': data,
                'source': f"SQL Server ({SQL_CONFIG['server']}/{SQL_CONFIG['database']})"
            })
        except Exception as e:
            self.send_json_response(500, {'success': False, 'error': f"Error al consultar Zonas: {str(e)}"})

    def handle_api_tareo_inasistencias(self):
        """Consulta ActividadTrabajador (mes actual + mes anterior / últimos 2 meses)
        para recuperar Zona y Cuartel de tareo en personal con Jornal SÍ + Inasistencia
        o personal cuya Zona Labores quede vacía en el periodo actual."""
        try:
            import pyodbc
        except ImportError:
            self.send_json_response(500, {'success': False, 'error': 'pyodbc no está instalado.'})
            return

        content_length = int(self.headers.get('Content-Length', 0))
        post_body = self.rfile.read(content_length) if content_length > 0 else b'{}'
        payload = json.loads(post_body.decode('utf-8')) if post_body else {}

        workers = payload.get('workers', [])
        mes = int(payload.get('mes') or datetime.date.today().month)
        anio = int(payload.get('anio') or datetime.date.today().year)

        if not workers:
            self.send_json_response(200, {'success': True, 'count': 0, 'tareos': {}})
            return

        import calendar
        last_day = calendar.monthrange(anio, mes)[1]
        hasta_dt = datetime.date(anio, mes, last_day)
        today = datetime.date.today()
        if anio == today.year and mes == today.month:
            hasta_dt = today

        # Rango extendido de respaldo: 2 meses (ISO YYYYMMDD para compatibilidad total con SQL Server)
        m_desde = mes - 2
        y_desde = anio
        while m_desde < 1:
            m_desde += 12
            y_desde -= 1
        desde_dt = datetime.date(y_desde, m_desde, 1)

        desde_str = f"{desde_dt.year:04d}{desde_dt.month:02d}{desde_dt.day:02d}"
        hasta_str = f"{hasta_dt.year:04d}{hasta_dt.month:02d}{hasta_dt.day:02d} 23:59:59"

        inasistencias_keywords = [
            'PERMISO CON', 'PERMISO SIN', 'PERMISO', 'VACACIONES', 'VACACION',
            'LICENCIA', 'LICENCIAS', 'PERSONAL CON S.P.L', 'PERSONAL CON SPL',
            'S.P.L', 'SPL', 'PERSONAL SUSPENDIDOS', 'PERSONAL SUSPENDIDO',
            'SUSPENSION', 'SUSPENDIDO', 'FALTA JUSTIFICADA', 'FALTA INJUSTIFICADA',
            'FALTA', 'INASISTENCIA', 'DESCANSO MEDICO', 'DESCANSO', 'MEDICO',
            'INCAPACIDAD', 'SUBSIDIO', 'MATERNIDAD', 'PATERNIDAD'
        ]

        # Agrupar trabajadores por empresa
        emp_groups = {}
        for w in workers:
            emp_id = int(w.get('idEmpresa') or 14)
            emp_groups.setdefault(emp_id, []).append(w)

        tareos_map = {}
        resolved_worker_keys = set()

        import re
        def clean_zona_desc(raw_z):
            if not raw_z:
                return ''
            return re.sub(r'\s*\(\s*(?:JOR\s*)?[\d\.]+\s*\)', '', str(raw_z), flags=re.IGNORECASE).strip()

        try:
            conn = get_sql_connection(timeout=90)
            cur = conn.cursor()

            for emp_id, emp_workers in emp_groups.items():
                id_to_rut = {}
                rut_to_id = {}
                missing_id_ruts = []

                for w in emp_workers:
                    wid = str(w.get('idTrabajador') or '').strip()
                    rut = str(w.get('rut') or '').strip()
                    if wid:
                        id_to_rut[wid] = rut
                        if rut:
                            rut_to_id[rut] = wid
                    elif rut:
                        missing_id_ruts.append(rut)

                # Si hay RUTs sin IdTrabajador, resolverlos en un solo query contra [Trabajador]
                if missing_id_ruts:
                    valid_int_ruts = [int(r) for r in missing_id_ruts if r.isdigit()]
                    if valid_int_ruts:
                        for i in range(0, len(valid_int_ruts), 200):
                            sub_ruts = valid_int_ruts[i:i + 200]
                            ph = ','.join('?' for _ in sub_ruts)
                            cur.execute(
                                f"SELECT RutTrabajador, IdTrabajador FROM Trabajador WITH (NOLOCK) WHERE IdEmpresa = ? AND RutTrabajador IN ({ph})",
                                (emp_id, *sub_ruts)
                            )
                            for rr in cur.fetchall():
                                r_str = str(rr[0]).strip()
                                wid_str = str(rr[1]).strip()
                                if wid_str:
                                    id_to_rut[wid_str] = r_str
                                    rut_to_id[r_str] = wid_str

                # Consultar Catálogo de Cuarteles (SPC_CUADRO_PREDIO_CUARTEL) para enriquecer códigos con descripción
                cuarteles_map = {}
                try:
                    cur.execute("EXEC SPC_CUADRO_PREDIO_CUARTEL @IDEMPRESA = ?", (str(emp_id),))
                    while cur.description is None:
                        if not cur.nextset():
                            break
                    if cur.description:
                        c_cols = [c[0] for c in cur.description]
                        for cr in cur.fetchall():
                            cd = dict(zip(c_cols, cr))
                            cod = str(cd.get('Cod.Cuartel') or '').strip().upper()
                            cuartel_desc = str(cd.get('Cuartel') or '').strip()
                            nombre_c = str(cd.get('Nombre Cuartel') or '').strip()
                            if cod:
                                cuarteles_map[cod] = cuartel_desc or f"{cod} {nombre_c}".strip()
                except Exception as ce:
                    print(f"Warning: No se pudo cargar SPC_CUADRO_PREDIO_CUARTEL para empresa {emp_id}: {ce}")

                def resolve_cuartel_desc(raw_c):
                    if not raw_c:
                        return ''
                    raw_str = str(raw_c).strip()
                    c_upper = raw_str.upper()
                    if c_upper in cuarteles_map and len(cuarteles_map[c_upper]) > len(raw_str):
                        return cuarteles_map[c_upper]
                    if cuarteles_map:
                        import re
                        m = re.match(r'^([A-Z]+)0*(\d+)([A-Z]*)$', c_upper)
                        if m:
                            prefix, num, suffix = m.groups()
                            for cand in [f"{prefix}{int(num):04d}{suffix}", f"{prefix}{int(num):03d}{suffix}", f"{prefix}{int(num):02d}{suffix}", f"{prefix}{int(num)}{suffix}"]:
                                if cand in cuarteles_map and len(cuarteles_map[cand]) > len(raw_str):
                                    return cuarteles_map[cand]
                    return raw_str

                # Consultar ActividadTrabajador directamente por lotes de 400 IdTrabajador
                all_wids = list(id_to_rut.keys())
                batch_size = 400
                for i in range(0, len(all_wids), batch_size):
                    chunk_wids = all_wids[i:i + batch_size]
                    ph = ','.join('?' for _ in chunk_wids)
                    sql = f"""
                        WITH RankedActividad AS (
                            SELECT 
                                a.IdTrabajador,
                                a.RutTrabajador,
                                a.FechaActividad,
                                CASE 
                                    WHEN z.Nombre IS NOT NULL AND LTRIM(RTRIM(z.Nombre)) <> '' 
                                    THEN RTRIM(CONVERT(varchar(20), a.IdZona)) + ' ' + LTRIM(RTRIM(z.Nombre))
                                    ELSE CONVERT(varchar(20), a.IdZona) 
                                END as Zona,
                                CASE 
                                    WHEN c.Nombre IS NOT NULL AND LTRIM(RTRIM(c.Nombre)) <> '' 
                                    THEN RTRIM(a.IdCuartel) + ' ' + LTRIM(RTRIM(c.Nombre))
                                    ELSE a.IdCuartel 
                                END as Cuartel,
                                act.Nombre as Actividad,
                                fam.Nombre as Labor,
                                ROW_NUMBER() OVER(
                                    PARTITION BY a.IdTrabajador 
                                    ORDER BY a.FechaActividad DESC
                                ) as rn
                            FROM ActividadTrabajador a WITH (NOLOCK)
                            LEFT JOIN [Zona] z WITH (NOLOCK) 
                                ON z.IdZona = a.IdZona AND z.IdEmpresa = a.IdEmpresa
                            LEFT JOIN [Cuartel] c WITH (NOLOCK)
                                ON c.IdCuartel = a.IdCuartel AND c.IdEmpresa = a.IdEmpresa AND c.IdZona = a.IdZona
                            LEFT JOIN [Actividades] act WITH (NOLOCK) 
                                ON act.IdActividad = a.IdActividad AND act.IdEmpresa = a.IdEmpresa
                            LEFT JOIN [FamiliaActividades] fam WITH (NOLOCK) 
                                ON fam.IdFamilia = a.IdFamilia AND fam.IdEmpresa = a.IdEmpresa
                            WHERE a.IdEmpresa = ?
                              AND a.IdTrabajador IN ({ph})
                              AND a.FechaActividad >= ?
                              AND a.FechaActividad <= ?
                              AND a.IdZona IS NOT NULL
                              AND a.IdZona > 0
                              AND (act.SwVacaciones IS NULL OR act.SwVacaciones = 0)
                              AND (act.SwLicencias IS NULL OR act.SwLicencias = 0)
                              AND (act.SwPermiso IS NULL OR act.SwPermiso = 0)
                              AND (act.SwPermisoConGose IS NULL OR act.SwPermisoConGose = 0)
                              AND (act.SwFaltaJustificada IS NULL OR act.SwFaltaJustificada = 0)
                              AND (act.SwDescanso IS NULL OR act.SwDescanso = 0)
                              AND (act.SwConSpl IS NULL OR act.SwConSpl = 0)
                              AND (act.SwConSus IS NULL OR act.SwConSus = 0)
                        )
                        SELECT IdTrabajador, RutTrabajador, FechaActividad, Zona, Cuartel, Actividad, Labor
                        FROM RankedActividad
                        WHERE rn <= 10
                        ORDER BY IdTrabajador, rn
                    """
                    cur.execute(sql, (emp_id, *chunk_wids, desde_str, hasta_str))
                    for r in cur.fetchall():
                        wid = str(r[0]).strip()
                        rut = str(r[1]).strip() if r[1] else id_to_rut.get(wid, '')
                        if not rut:
                            continue
                        emp_key = f"{rut}_{emp_id}"
                        if emp_key in tareos_map:
                            continue

                        act_name = str(r[5] or '').strip().upper()
                        lab_name = str(r[6] or '').strip().upper()

                        # Filtro defensivo de palabras clave
                        is_inasist = any(kw in act_name or (lab_name and kw in lab_name) for kw in inasistencias_keywords)
                        if is_inasist:
                            continue

                        zona_val = clean_zona_desc(r[3])
                        if not zona_val or zona_val == '0':
                            continue

                        fec = r[2]
                        fec_str = fec.strftime('%Y-%m-%d') if isinstance(fec, (datetime.date, datetime.datetime)) else str(fec)
                        cuartel_val = resolve_cuartel_desc(r[4])
                        info = {
                            'fecha': fec_str,
                            'zona': zona_val,
                            'cuartel': cuartel_val,
                            'actividad': str(r[5] or '').strip(),
                            'labor': str(r[6] or '').strip()
                        }
                        tareos_map[emp_key] = info
                        if rut not in tareos_map:
                            tareos_map[rut] = info
                        resolved_worker_keys.add(emp_key)

                # Si aún quedan trabajadores sin tareo y tienen RUT numérico, intentar búsqueda complementaria por RutTrabajador
                unresolved_ruts = list({
                    int(str(w.get('rut')).strip()) for w in emp_workers
                    if str(w.get('rut') or '').strip().isdigit() and f"{str(w.get('rut')).strip()}_{emp_id}" not in tareos_map
                })
                if unresolved_ruts:
                    for i in range(0, len(unresolved_ruts), batch_size):
                        chunk_ruts = unresolved_ruts[i:i + batch_size]
                        ph = ','.join('?' for _ in chunk_ruts)
                        sql_rut = f"""
                            WITH RankedActividadRut AS (
                                SELECT 
                                    a.IdTrabajador,
                                    a.RutTrabajador,
                                    a.FechaActividad,
                                    CASE 
                                        WHEN z.Nombre IS NOT NULL AND LTRIM(RTRIM(z.Nombre)) <> '' 
                                        THEN RTRIM(CONVERT(varchar(20), a.IdZona)) + ' ' + LTRIM(RTRIM(z.Nombre))
                                        ELSE CONVERT(varchar(20), a.IdZona) 
                                    END as Zona,
                                    CASE 
                                        WHEN c.Nombre IS NOT NULL AND LTRIM(RTRIM(c.Nombre)) <> '' 
                                        THEN RTRIM(a.IdCuartel) + ' ' + LTRIM(RTRIM(c.Nombre))
                                        ELSE a.IdCuartel 
                                    END as Cuartel,
                                    act.Nombre as Actividad,
                                    fam.Nombre as Labor,
                                    ROW_NUMBER() OVER(
                                        PARTITION BY a.RutTrabajador 
                                        ORDER BY a.FechaActividad DESC
                                    ) as rn
                                FROM ActividadTrabajador a WITH (NOLOCK)
                                LEFT JOIN [Zona] z WITH (NOLOCK) 
                                    ON z.IdZona = a.IdZona AND z.IdEmpresa = a.IdEmpresa
                                LEFT JOIN [Cuartel] c WITH (NOLOCK)
                                    ON c.IdCuartel = a.IdCuartel AND c.IdEmpresa = a.IdEmpresa AND c.IdZona = a.IdZona
                                LEFT JOIN [Actividades] act WITH (NOLOCK) 
                                    ON act.IdActividad = a.IdActividad AND act.IdEmpresa = a.IdEmpresa
                                LEFT JOIN [FamiliaActividades] fam WITH (NOLOCK) 
                                    ON fam.IdFamilia = a.IdFamilia AND fam.IdEmpresa = a.IdEmpresa
                                WHERE a.IdEmpresa = ?
                                  AND a.RutTrabajador IN ({ph})
                                  AND a.FechaActividad >= ?
                                  AND a.FechaActividad <= ?
                                  AND a.IdZona IS NOT NULL
                                  AND a.IdZona > 0
                                  AND (act.SwVacaciones IS NULL OR act.SwVacaciones = 0)
                                  AND (act.SwLicencias IS NULL OR act.SwLicencias = 0)
                                  AND (act.SwPermiso IS NULL OR act.SwPermiso = 0)
                                  AND (act.SwPermisoConGose IS NULL OR act.SwPermisoConGose = 0)
                                  AND (act.SwFaltaJustificada IS NULL OR act.SwFaltaJustificada = 0)
                                  AND (act.SwDescanso IS NULL OR act.SwDescanso = 0)
                                  AND (act.SwConSpl IS NULL OR act.SwConSpl = 0)
                                  AND (act.SwConSus IS NULL OR act.SwConSus = 0)
                            )
                            SELECT IdTrabajador, RutTrabajador, FechaActividad, Zona, Cuartel, Actividad, Labor
                            FROM RankedActividadRut
                            WHERE rn <= 10
                            ORDER BY RutTrabajador, rn
                        """
                        cur.execute(sql_rut, (emp_id, *chunk_ruts, desde_str, hasta_str))
                        for r in cur.fetchall():
                            rut = str(r[1]).strip()
                            if not rut:
                                continue
                            emp_key = f"{rut}_{emp_id}"
                            if emp_key in tareos_map:
                                continue
                            act_name = str(r[5] or '').strip().upper()
                            lab_name = str(r[6] or '').strip().upper()
                            is_inasist = any(kw in act_name or (lab_name and kw in lab_name) for kw in inasistencias_keywords)
                            if is_inasist:
                                continue
                            zona_val = clean_zona_desc(r[3])
                            if not zona_val or zona_val == '0':
                                continue
                            fec = r[2]
                            fec_str = fec.strftime('%Y-%m-%d') if isinstance(fec, (datetime.date, datetime.datetime)) else str(fec)
                            cuartel_val = resolve_cuartel_desc(r[4])
                            info = {
                                'fecha': fec_str,
                                'zona': zona_val,
                                'cuartel': cuartel_val,
                                'actividad': str(r[5] or '').strip(),
                                'labor': str(r[6] or '').strip()
                            }
                            tareos_map[emp_key] = info
                            if rut not in tareos_map:
                                tareos_map[rut] = info
                            resolved_worker_keys.add(emp_key)
            conn.close()
        except Exception as e_batch:
            print(f"Advertencia en consulta por lotes de tareos: {e_batch}")

        self.send_json_response(200, {
            'success': True,
            'count': len(resolved_worker_keys),
            'tareos': tareos_map,
            'range': f"{desde_dt.strftime('%d-%m-%Y')} a {hasta_dt.strftime('%d-%m-%Y')}"
        })

    def _rows_to_dicts(self, columns, raw_rows):
        data = []
        for row in raw_rows:
            obj = {}
            for idx, col_name in enumerate(columns):
                val = row[idx]
                col_lower = col_name.lower()
                if val is None:
                    obj[col_name] = ''
                elif isinstance(val, datetime.datetime):
                    if val.year <= 1900 or 'hora' in col_lower or 'turno' in col_lower:
                        obj[col_name] = val.strftime('%H:%M')
                    elif val.hour != 0 or val.minute != 0 or val.second != 0:
                        obj[col_name] = val.strftime('%Y-%m-%d %H:%M:%S')
                    else:
                        obj[col_name] = val.strftime('%Y-%m-%d')
                elif isinstance(val, datetime.date):
                    obj[col_name] = val.strftime('%Y-%m-%d')
                elif isinstance(val, datetime.time):
                    obj[col_name] = val.strftime('%H:%M')
                elif isinstance(val, decimal.Decimal):
                    obj[col_name] = float(val)
                else:
                    obj[col_name] = val
            data.append(obj)
        return data

    def send_json_response(self, status_code, data_dict):
        json_bytes = json.dumps(data_dict, default=json_serial, ensure_ascii=False).encode('utf-8')
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(json_bytes)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json_bytes)

def find_free_port(start_port=5500):
    """Encuentra un puerto libre para iniciar el servidor."""
    port = start_port
    while port < 6000:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(('127.0.0.1', port)) != 0:
                return port
        port += 1
    return 5500

_single_instance_mutex = None

def check_single_instance():
    """Verifica si ya existe una instancia de ConsolidadorRRHH ejecutándose.
    Si ya existe, enfoca su ventana existente y termina esta segunda instancia
    para evitar que se abra doble programa."""
    global _single_instance_mutex
    if sys.platform != 'win32':
        return None
    try:
        import ctypes
        mutex_name = "Global\\ConsolidadorRRHH_SingleInstance_Mutex_v1"
        mutex = ctypes.windll.kernel32.CreateMutexW(None, False, mutex_name)
        last_error = ctypes.windll.kernel32.GetLastError()
        ERROR_ALREADY_EXISTS = 183
        if last_error == ERROR_ALREADY_EXISTS:
            found_hwnd = None
            def enum_cb(hwnd, lparam):
                nonlocal found_hwnd
                if ctypes.windll.user32.IsWindowVisible(hwnd):
                    length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                    if length > 0:
                        buff = ctypes.create_unicode_buffer(length + 1)
                        ctypes.windll.user32.GetWindowTextW(hwnd, buff, length + 1)
                        title = buff.value
                        if 'Consolidador' in title or 'Unifrutti' in title:
                            found_hwnd = hwnd
                            return False
                return True

            WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.c_int)
            ctypes.windll.user32.EnumWindows(WNDENUMPROC(enum_cb), 0)

            if found_hwnd:
                SW_RESTORE = 9
                ctypes.windll.user32.ShowWindow(found_hwnd, SW_RESTORE)
                ctypes.windll.user32.SetForegroundWindow(found_hwnd)
            os._exit(0)
        _single_instance_mutex = mutex
        return mutex
    except Exception:
        return None

def main():
    if sys.platform == 'win32' and hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass

    print("=" * 65)
    print("  CONSOLIDADOR DE PERSONAL, LABORES Y MARCACIONES (RRHH PRO)")
    print(f"  Conector SQL Server: {SQL_CONFIG.get('server')} ({SQL_CONFIG.get('database')}) | Usuario: {SQL_CONFIG.get('uid')}")
    print(f"  Archivo de Configuración: {get_config_file_path()}")
    print("=" * 65)
    print("\nIniciando aplicación de escritorio...")

    port = find_free_port()
    server_address = ('127.0.0.1', port)
    httpd = ThreadingHTTPServer(server_address, CustomHTTPHandler)
    url = f"http://127.0.0.1:{port}/index.html"

    # Iniciar servidor HTTP en segundo plano
    server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    server_thread.start()

    print(f"[OK] Motor interno activo en: {url}")
    print("[OK] Abriendo ventana nativa de escritorio...")

    # Hilo para establecer el icono nativo de la ventana de Windows (Unifrutti)
    def set_native_window_icon():
        for _ in range(15):
            time.sleep(0.5)
            try:
                import ctypes
                icon_path = get_resource_path('icon.ico')
                if not os.path.exists(icon_path):
                    icon_path = os.path.abspath('icon.ico')
                if os.path.exists(icon_path):
                    IMAGE_ICON = 1
                    LR_LOADFROMFILE = 0x00000010
                    hicon_big = ctypes.windll.user32.LoadImageW(0, icon_path, IMAGE_ICON, 32, 32, LR_LOADFROMFILE)
                    hicon_sm = ctypes.windll.user32.LoadImageW(0, icon_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
                    WM_SETICON = 0x0080
                    ICON_SMALL = 0
                    ICON_BIG = 1

                    SW_MAXIMIZE = 3
                    found = False
                    def enum_cb(hwnd, lparam):
                        nonlocal found
                        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                        if length > 0:
                            buff = ctypes.create_unicode_buffer(length + 1)
                            ctypes.windll.user32.GetWindowTextW(hwnd, buff, length + 1)
                            title = buff.value
                            if 'Consolidador' in title or 'Unifrutti' in title:
                                if hicon_sm:
                                    ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, hicon_sm)
                                if hicon_big:
                                    ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, hicon_big)
                                ctypes.windll.user32.ShowWindow(hwnd, SW_MAXIMIZE)
                                found = True
                        return True

                    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.c_int)
                    ctypes.windll.user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
                    if found:
                        break
            except Exception:
                pass

    threading.Thread(target=set_native_window_icon, daemon=True).start()

    app_local_data = os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), 'ConsolidadorRRHH_Data')
    try:
        os.makedirs(app_local_data, exist_ok=True)
    except Exception:
        pass

    use_webview = True
    try:
        import webview
        window = webview.create_window(
            title='Consolidador de Personal, Labores y Marcaciones - Unifrutti (v2.4)',
            url=url,
            width=1360,
            height=880,
            min_size=(1024, 650),
            resizable=True,
            text_select=True,
            confirm_close=False,
            maximized=True
        )
        webview.start(gui='edgechromium', debug=False, storage_path=app_local_data)
        print("\nAplicación cerrada por el usuario.")
        try:
            httpd.server_close()
        except Exception:
            pass
        os._exit(0)
    except Exception as e:
        print(f"Modo ventana alternativa ({e})...")
        use_webview = False

    if not use_webview:
        # Fallback a Edge App Mode (ventana independiente maximizada sin barras, sin sincronización ni OneDrive)
        import subprocess
        opened = False
        edge_paths = [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"
        ]
        edge_data_dir = os.path.join(app_local_data, 'EdgeProfile')
        for ep in edge_paths:
            if os.path.exists(ep):
                try:
                    cmd = [
                        ep,
                        f"--app={url}",
                        f"--user-data-dir={edge_data_dir}",
                        "--no-first-run",
                        "--no-default-browser-check",
                        "--disable-sync",
                        "--disable-features=msEdgeSync,msHub",
                        "--start-maximized"
                    ]
                    subprocess.Popen(cmd)
                    opened = True
                    break
                except Exception:
                    pass

        if not opened:
            webbrowser.open(url)

        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            print("\nCerrando servidor...")
            try:
                httpd.server_close()
            except Exception:
                pass
            os._exit(0)

if __name__ == '__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    check_single_instance()
    main()

