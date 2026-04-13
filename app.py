import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import dash
from dash import dcc, html, Input, Output, callback
import dash_bootstrap_components as dbc
import os

# ------------------------------------------------------------
# CARGA DE DATOS
# ------------------------------------------------------------
df = pd.read_excel("plantaf.xlsx", sheet_name="planta_f")
df['fecha'] = pd.to_datetime(df['fecha'])
df['unidades_buenas'] = df['unidades_producidas'] - df['defectos'] - df['retrabajo_unidades']
df['tasa_calidad'] = df['unidades_buenas'] / df['unidades_producidas']
df['margen_unitario'] = df['precio_venta'] - df['costo_unitario']
df['cumplimiento'] = df['a_tiempo']
df['tiempo_ciclo_objetivo'] = df.groupby('producto')['tiempo_ciclo_min'].transform(lambda x: x.quantile(0.10))
df['eficiencia_tiempo_ciclo'] = df['tiempo_ciclo_objetivo'] / df['tiempo_ciclo_min']
df['eficiencia_tiempo_ciclo'] = df['eficiencia_tiempo_ciclo'].clip(upper=1.0)

# KPIs info
kpi_info = {
    "calidad": {
        "nombre": "Tasa de Calidad (Yield)",
        "formula": "(Unidades Producidas - Defectos - Retrabajos) / Unidades Producidas",
        "smart": {
            "Específico": "Medir el porcentaje de unidades que cumplen con los estándares de calidad sin necesidad de retrabajo.",
            "Medible": "Se calcula diariamente a partir de los registros de producción, defectos y retrabajos.",
            "Alcanzable": "Meta objetivo del 95% para todos los productos.",
            "Relevante": "Impacta directamente la satisfacción del cliente y los costos de no calidad.",
            "Temporal": "Se evalúa semanalmente con revisión mensual de tendencias."
        }
    },
    "defectos": {
        "nombre": "Tasa de Defectos",
        "formula": "Defectos / Unidades Producidas",
        "smart": {
            "Específico": "Porcentaje de unidades con defectos detectados durante la producción.",
            "Medible": "Conteo directo de defectos registrados por lote.",
            "Alcanzable": "Reducir la tasa por debajo del 3% en el próximo trimestre.",
            "Relevante": "Principal impulsor de costos de desperdicio y retrabajo.",
            "Temporal": "Monitoreo diario con objetivo de mejora continua mensual."
        }
    },
    "retrabajo": {
        "nombre": "Tasa de Retrabajo",
        "formula": "Unidades Retrabajadas / Unidades Producidas",
        "smart": {
            "Específico": "Proporción de unidades que requieren reproceso para alcanzar la calidad.",
            "Medible": "Registro manual de unidades enviadas a retrabajo.",
            "Alcanzable": "Mantener por debajo del 5%.",
            "Relevante": "Afecta la eficiencia de línea y los costos operativos.",
            "Temporal": "Revisión semanal con acciones correctivas inmediatas."
        }
    },
    "margen": {
        "nombre": "Margen de Contribución Unitario Promedio",
        "formula": "Precio Venta - Costo Unitario",
        "smart": {
            "Específico": "Ganancia bruta por unidad antes de gastos fijos.",
            "Medible": "Calculado a partir de los datos financieros del sistema.",
            "Alcanzable": "Incrementar un 5% mediante reducción de costos variables.",
            "Relevante": "Indicador clave de rentabilidad operativa.",
            "Temporal": "Evaluación mensual contra presupuesto."
        }
    },
    "cumplimiento": {
        "nombre": "Cumplimiento de Entrega a Tiempo",
        "formula": "Registros con a_tiempo=1 / Total registros",
        "smart": {
            "Específico": "Porcentaje de órdenes entregadas en la fecha comprometida.",
            "Medible": "Registro binario por cada lote producido.",
            "Alcanzable": "Meta corporativa del 98%.",
            "Relevante": "Crítico para la confianza del cliente.",
            "Temporal": "Seguimiento diario con reporte mensual a dirección."
        }
    },
    "horas_extra": {
        "nombre": "Horas Extra Promedio por Día",
        "formula": "Promedio de horas_extra por registro",
        "smart": {
            "Específico": "Cantidad promedio de horas extra utilizadas por turno/día.",
            "Medible": "Registro del sistema de control de asistencia.",
            "Alcanzable": "Reducir a menos de 1 hora/día en turnos regulares.",
            "Relevante": "Impacta costos laborales y fatiga del personal.",
            "Temporal": "Control semanal."
        }
    },
    "paros": {
        "nombre": "Tiempo de Paros Promedio (min/día)",
        "formula": "Promedio de paros_min por registro",
        "smart": {
            "Específico": "Minutos promedio de paros no programados por día.",
            "Medible": "Registro en bitácora de producción.",
            "Alcanzable": "Reducir un 20% respecto al año anterior.",
            "Relevante": "Afecta directamente la capacidad de producción.",
            "Temporal": "Análisis diario con reuniones de piso."
        }
    }
}

# App
app = dash.Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])
app.title = "Dashboard Planta"
server = app.server

app.layout = dbc.Container([
    dbc.Row(dbc.Col(html.H1("📊 Dashboard de Control de Producción", className="text-center mb-4"))),
    dbc.Row([
        dbc.Col([html.Label("Rango de Fechas"),
                 dcc.DatePickerRange(id='date-range', start_date=df['fecha'].min(), end_date=df['fecha'].max(),
                                     display_format='DD/MM/YYYY', className="mb-2")], width=3),
        dbc.Col([html.Label("Turno"),
                 dcc.Dropdown(id='turno-dropdown', options=[{'label': t, 'value': t} for t in df['turno'].unique()],
                              multi=True, placeholder="Todos")], width=2),
        dbc.Col([html.Label("Línea"),
                 dcc.Dropdown(id='linea-dropdown', options=[{'label': l, 'value': l} for l in df['linea'].unique()],
                              multi=True, placeholder="Todas")], width=2),
        dbc.Col([html.Label("Producto"),
                 dcc.Dropdown(id='producto-dropdown', options=[{'label': p, 'value': p} for p in df['producto'].unique()],
                              multi=True, placeholder="Todos")], width=3),
        dbc.Col([html.Label("Operador"),
                 dcc.Dropdown(id='operador-dropdown', options=[{'label': o, 'value': o} for o in df['operador'].unique()],
                              multi=True, placeholder="Todos")], width=2)
    ], className="mb-4"),
    dbc.Row(id='kpi-cards', className="mb-4"),
    dbc.Row([dbc.Col(dcc.Graph(id='trend-quality'), width=6), dbc.Col(dcc.Graph(id='trend-production'), width=6)]),
    dbc.Row([dbc.Col(dcc.Graph(id='scatter-ciclo-temp'), width=6), dbc.Col(dcc.Graph(id='bar-turno-linea'), width=6)]),
    dbc.Row([dbc.Col(dcc.Graph(id='pie-producto'), width=6), dbc.Col(dcc.Graph(id='hist-margen'), width=6)]),
    html.Hr(),
    html.P("Dashboard actualizado en tiempo real • Diseño Tufte & Few", className="text-muted text-center")
], fluid=True)

@callback(
    [Output('kpi-cards', 'children'),
     Output('trend-quality', 'figure'),
     Output('trend-production', 'figure'),
     Output('scatter-ciclo-temp', 'figure'),
     Output('bar-turno-linea', 'figure'),
     Output('pie-producto', 'figure'),
     Output('hist-margen', 'figure')],
    [Input('date-range', 'start_date'),
     Input('date-range', 'end_date'),
     Input('turno-dropdown', 'value'),
     Input('linea-dropdown', 'value'),
     Input('producto-dropdown', 'value'),
     Input('operador-dropdown', 'value')]
)
def update_dashboard(start_date, end_date, turnos, lineas, productos, operadores):
    mask = (df['fecha'] >= start_date) & (df['fecha'] <= end_date)
    if turnos: mask &= df['turno'].isin(turnos)
    if lineas: mask &= df['linea'].isin(lineas)
    if productos: mask &= df['producto'].isin(productos)
    if operadores: mask &= df['operador'].isin(operadores)
    dff = df.loc[mask].copy()
    if dff.empty:
        empty_fig = go.Figure().add_annotation(text="No hay datos para los filtros", showarrow=False)
        empty_fig.update_layout(template="simple_white")
        return [], empty_fig, empty_fig, empty_fig, empty_fig, empty_fig, empty_fig

    total_unid = dff['unidades_producidas'].sum()
    total_def = dff['defectos'].sum()
    total_ret = dff['retrabajo_unidades'].sum()
    calidad = (total_unid - total_def - total_ret) / total_unid if total_unid else 0
    tasa_def = total_def / total_unid if total_unid else 0
    tasa_ret = total_ret / total_unid if total_unid else 0
    margen_prom = dff['margen_unitario'].mean()
    cumpl = dff['cumplimiento'].mean() * 100
    he_prom = dff['horas_extra'].mean()
    paros_prom = dff['paros_min'].mean()

    def kpi_card(title, value, fmt, info_key):
        smart_text = "\n".join([f"• {k}: {v}" for k,v in kpi_info[info_key]['smart'].items()])
        tooltip = f"{kpi_info[info_key]['nombre']}\nFórmula: {kpi_info[info_key]['formula']}\n\n{smart_text}"
        return dbc.Col(dbc.Card([
            html.Div([html.Span(title, className="h6"),
                      html.I(className="bi bi-info-circle-fill ms-2", id=f"info-{info_key}", style={"cursor":"pointer","color":"#0d6efd"})],
                     className="d-flex align-items-center"),
            html.H3(f"{value:{fmt}}" if 'h' not in fmt else f"{value:.2f} h", className="text-center my-2"),
            dbc.Tooltip(tooltip, target=f"info-{info_key}", placement="bottom", style={"white-space":"pre-line"})
        ], body=True, className="shadow-sm"), width=2)

    cards = [
        kpi_card("Calidad", calidad, ".1%", "calidad"),
        kpi_card("Defectos", tasa_def, ".1%", "defectos"),
        kpi_card("Retrabajo", tasa_ret, ".1%", "retrabajo"),
        kpi_card("Margen Unit.", margen_prom, ".2f", "margen"),
        kpi_card("Cumplimiento", cumpl, ".1f%%", "cumplimiento"),
        kpi_card("Horas Extra", he_prom, ".2f h", "horas_extra"),
        kpi_card("Paros", paros_prom, ".1f min", "paros"),
    ]

    template = "simple_white"
    daily_q = dff.groupby('fecha').apply(lambda x: (x['unidades_producidas'].sum() - x['defectos'].sum() - x['retrabajo_unidades'].sum()) / x['unidades_producidas'].sum()).reset_index(name='calidad')
    fig_q = px.line(daily_q, x='fecha', y='calidad', title="Tasa de Calidad Diaria", template=template)
    fig_q.update_traces(line=dict(color='#2ca02c', width=2))
    fig_q.update_layout(yaxis_tickformat='.0%', hovermode='x unified')
    
    daily_p = dff.groupby('fecha').agg({'unidades_producidas':'sum', 'defectos':'sum'}).reset_index()
    fig_p = make_subplots(specs=[[{"secondary_y": True}]])
    fig_p.add_trace(go.Bar(x=daily_p['fecha'], y=daily_p['unidades_producidas'], name="Unidades", marker_color='#1f77b4'))
    fig_p.add_trace(go.Scatter(x=daily_p['fecha'], y=daily_p['defectos'], name="Defectos", mode='lines+markers', marker_color='#d62728', yaxis='y2'))
    fig_p.update_layout(title="Producción vs Defectos Diarios", template=template, hovermode='x unified')
    fig_p.update_yaxes(title_text="Unidades Producidas", secondary_y=False)
    fig_p.update_yaxes(title_text="Defectos", secondary_y=True)
    
    fig_s = px.scatter(dff, x='temp_horno_c', y='tiempo_ciclo_min', color='producto', title="Temperatura Horno vs Tiempo de Ciclo", template=template, opacity=0.7)
    
    tl = dff.groupby(['turno', 'linea'])['unidades_producidas'].sum().reset_index()
    fig_b = px.bar(tl, x='turno', y='unidades_producidas', color='linea', barmode='group', title="Producción por Turno y Línea", template=template)
    
    prod_cnt = dff['producto'].value_counts().reset_index()
    prod_cnt.columns = ['producto', 'registros']
    fig_pie = px.pie(prod_cnt, values='registros', names='producto', title="Lotes por Producto", template=template, hole=0.4)
    
    fig_h = px.histogram(dff, x='margen_unitario', nbins=30, title="Distribución del Margen Unitario", template=template, color_discrete_sequence=['#17becf'])

    for fig in [fig_q, fig_p, fig_s, fig_b, fig_pie, fig_h]:
        fig.update_layout(font=dict(size=12), title_x=0.5, margin=dict(l=40,r=20,t=60,b=40),
                          plot_bgcolor='white', paper_bgcolor='white')
        fig.update_xaxes(showgrid=False)
        fig.update_yaxes(showgrid=False)

    return cards, fig_q, fig_p, fig_s, fig_b, fig_pie, fig_h

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 8050)))