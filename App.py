from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from datetime import datetime
import sqlite3
import os

app = Flask(__name__)
CORS(app)

# Base de datos de precios oficiales (Canasta Familiar Bolivia)
PRECIOS_OFICIALES = {
    "Arroz": {"precio": 6.50, "unidad": "kg", "categoria": "Granos"},
    "Azúcar": {"precio": 5.20, "unidad": "kg", "categoria": "Básicos"},
    "Aceite": {"precio": 12.80, "unidad": "litro", "categoria": "Aceites"},
    "Pan": {"precio": 0.50, "unidad": "unidad", "categoria": "Panadería"},
    "Leche": {"precio": 7.50, "unidad": "litro", "categoria": "Lácteos"},
    "Huevos": {"precio": 0.80, "unidad": "unidad", "categoria": "Proteínas"},
    "Pollo": {"precio": 18.00, "unidad": "kg", "categoria": "Carnes"},
    "Carne de Res": {"precio": 35.00, "unidad": "kg", "categoria": "Carnes"},
    "Tomate": {"precio": 8.00, "unidad": "kg", "categoria": "Verduras"},
    "Cebolla": {"precio": 6.00, "unidad": "kg", "categoria": "Verduras"},
    "Papa": {"precio": 4.50, "unidad": "kg", "categoria": "Tubérculos"},
    "Zanahoria": {"precio": 5.00, "unidad": "kg", "categoria": "Verduras"},
    "Fideos": {"precio": 6.00, "unidad": "kg", "categoria": "Granos"},
    "Harina": {"precio": 4.80, "unidad": "kg", "categoria": "Básicos"},
    "Sal": {"precio": 2.50, "unidad": "kg", "categoria": "Básicos"},
    "Plátano": {"precio": 5.50, "unidad": "kg", "categoria": "Frutas"},
    "Naranja": {"precio": 6.50, "unidad": "kg", "categoria": "Frutas"},
    "Manzana": {"precio": 12.00, "unidad": "kg", "categoria": "Frutas"},
    "Queso": {"precio": 45.00, "unidad": "kg", "categoria": "Lácteos"},
    "Mantequilla": {"precio": 28.00, "unidad": "kg", "categoria": "Lácteos"}
}

# Inicializar base de datos
def init_db():
    conn = sqlite3.connect('precios.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS reportes
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  producto TEXT NOT NULL,
                  precio_oficial REAL NOT NULL,
                  precio_reportado REAL NOT NULL,
                  diferencia REAL NOT NULL,
                  porcentaje REAL NOT NULL,
                  hay_sobreprecio INTEGER NOT NULL,
                  ubicacion TEXT,
                  fecha TEXT NOT NULL)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS estadisticas
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  producto TEXT NOT NULL,
                  total_reportes INTEGER DEFAULT 0,
                  reportes_sobreprecio INTEGER DEFAULT 0,
                  precio_promedio REAL DEFAULT 0)''')
    conn.commit()
    conn.close()

# Ruta principal
@app.route('/')
def index():
    return render_template('index.html')

# API: Obtener lista de productos
@app.route('/api/productos', methods=['GET'])
def obtener_productos():
    productos = []
    for nombre, datos in PRECIOS_OFICIALES.items():
        productos.append({
            'nombre': nombre,
            'precio': datos['precio'],
            'unidad': datos['unidad'],
            'categoria': datos['categoria']
        })
    return jsonify(productos)

# API: Verificar precio
@app.route('/api/verificar', methods=['POST'])
def verificar_precio():
    try:
        data = request.json
        producto = data.get('producto')
        precio_reportado = float(data.get('precio_reportado'))
        ubicacion = data.get('ubicacion', 'No especificada')
        
        if producto not in PRECIOS_OFICIALES:
            return jsonify({'error': 'Producto no encontrado'}), 404
        
        oficial = PRECIOS_OFICIALES[producto]
        precio_oficial = oficial['precio']
        diferencia = round(precio_reportado - precio_oficial, 2)
        porcentaje = round((diferencia / precio_oficial) * 100, 1)
        hay_sobreprecio = 1 if diferencia > 0 else 0
        
        # Guardar en base de datos
        conn = sqlite3.connect('precios.db')
        c = conn.cursor()
        fecha = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        c.execute('''INSERT INTO reportes 
                     (producto, precio_oficial, precio_reportado, diferencia, 
                      porcentaje, hay_sobreprecio, ubicacion, fecha)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                  (producto, precio_oficial, precio_reportado, diferencia,
                   porcentaje, hay_sobreprecio, ubicacion, fecha))
        
        # Actualizar estadísticas
        c.execute('SELECT * FROM estadisticas WHERE producto = ?', (producto,))
        stat = c.fetchone()
        
        if stat:
            total = stat[2] + 1
            sobreprecios = stat[3] + hay_sobreprecio
            promedio = ((stat[4] * stat[2]) + precio_reportado) / total
            c.execute('''UPDATE estadisticas 
                         SET total_reportes = ?, reportes_sobreprecio = ?, precio_promedio = ?
                         WHERE producto = ?''',
                      (total, sobreprecios, round(promedio, 2), producto))
        else:
            c.execute('''INSERT INTO estadisticas 
                         (producto, total_reportes, reportes_sobreprecio, precio_promedio)
                         VALUES (?, ?, ?, ?)''',
                      (producto, 1, hay_sobreprecio, precio_reportado))
        
        conn.commit()
        conn.close()
        
        resultado = {
            'producto': producto,
            'precio_oficial': precio_oficial,
            'precio_reportado': precio_reportado,
            'diferencia': diferencia,
            'porcentaje': porcentaje,
            'hay_sobreprecio': bool(hay_sobreprecio),
            'unidad': oficial['unidad'],
            'fecha': fecha
        }
        
        return jsonify(resultado)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# API: Obtener historial de reportes
@app.route('/api/historial', methods=['GET'])
def obtener_historial():
    try:
        limite = request.args.get('limite', 20, type=int)
        conn = sqlite3.connect('precios.db')
        c = conn.cursor()
        c.execute('''SELECT producto, precio_oficial, precio_reportado, 
                     diferencia, porcentaje, hay_sobreprecio, ubicacion, fecha
                     FROM reportes ORDER BY fecha DESC LIMIT ?''', (limite,))
        reportes = c.fetchall()
        conn.close()
        
        resultado = []
        for r in reportes:
            resultado.append({
                'producto': r[0],
                'precio_oficial': r[1],
                'precio_reportado': r[2],
                'diferencia': r[3],
                'porcentaje': r[4],
                'hay_sobreprecio': bool(r[5]),
                'ubicacion': r[6],
                'fecha': r[7]
            })
        
        return jsonify(resultado)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# API: Obtener estadísticas
@app.route('/api/estadisticas', methods=['GET'])
def obtener_estadisticas():
    try:
        conn = sqlite3.connect('precios.db')
        c = conn.cursor()
        c.execute('SELECT * FROM estadisticas ORDER BY total_reportes DESC')
        stats = c.fetchall()
        conn.close()
        
        resultado = []
        for s in stats:
            resultado.append({
                'producto': s[1],
                'total_reportes': s[2],
                'reportes_sobreprecio': s[3],
                'precio_promedio': s[4],
                'porcentaje_sobreprecio': round((s[3] / s[2] * 100), 1) if s[2] > 0 else 0
            })
        
        return jsonify(resultado)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    init_db()
    print("🚀 Iniciando Precio Justo Bolivia...")
    print("📱 Abre tu navegador en: http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)