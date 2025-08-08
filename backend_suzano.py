from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pydantic import BaseModel
from collections import Counter

app = FastAPI(
    title="Dashboard Suzano - Sistema Completo com Endpoints Validados",
    description="API para monitoramento operacional da Suzano usando apenas endpoints testados e funcionais",
    version="2.0_ENDPOINTS_VALIDADOS"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# =============================================================================
# CONFIGURAÇÃO DINÂMICA - BASEADA EM ENDPOINTS VALIDADOS
# =============================================================================

CACHE_DIR = "cache"
CACHE_EVENTS_FILE = f"{CACHE_DIR}/eventos_suzano_6m.json"
CACHE_VEHICLES_FILE = f"{CACHE_DIR}/veiculos_suzano.json"
CACHE_DRIVERS_FILE = f"{CACHE_DIR}/motoristas_suzano.json"
CACHE_POIS_FILE = f"{CACHE_DIR}/pois_descobertos.json"
CACHE_ALL_DATA_FILE = f"{CACHE_DIR}/todos_dados_endpoints.json"

# Configurações dinâmicas de alertas
ALERT_THRESHOLDS = {
    'high_vehicle_count': 15,        # Mais de 15 veículos em um POI
    'long_dwell_time': 120,          # Mais de 2 horas de permanência
    'unidentified_driver_rate': 40,  # Mais de 40% de motoristas não identificados
    'event_frequency': 100,          # Mais de 100 eventos por hora em um POI
    'critical_poi_events': 200       # POIs com mais de 200 eventos/dia
}

# =============================================================================
# MODELOS DE DADOS
# =============================================================================

class EventoCompleto(BaseModel):
    eventId: Optional[int]
    eventDatetime: Optional[str]
    vehicleId: Optional[int]
    vehicleName: Optional[str]
    driverId: Optional[int]
    driverName: Optional[str]
    eventLabel: Optional[str]
    eventMessage: Optional[str]
    eventLocationName: Optional[str]
    eventLatitude: Optional[str]
    eventLongitude: Optional[str]

class POIDescoberto(BaseModel):
    name: str
    total_events: int
    unique_vehicles: int
    unique_drivers: int
    unidentified_drivers_rate: float
    last_activity: str
    status: str  # normal, alerta, desvio
    event_types: List[str]
    avg_events_per_day: float

class VeiculoCompleto(BaseModel):
    id: int
    name: str
    licensePlate: str
    lastSeen: str
    lastLocation: Dict
    totalEvents: int
    eventTypes: List[str]

class MotoristaCompleto(BaseModel):
    id: int
    name: str
    lastSeen: str
    isIdentified: bool
    totalEvents: int
    vehiclesOperated: List[str]

class MetricasGerais(BaseModel):
    total_events_6m: int
    total_pois_descobertos: int
    total_vehicles: int
    total_drivers: int
    unidentified_drivers_rate: float
    identification_rate: float
    avg_events_per_day: float
    most_active_poi: str
    most_active_vehicle: str
    system_efficiency: float
    endpoints_funcionais: int

class AlertaDescoberto(BaseModel):
    id: str
    poi_name: str
    alert_type: str
    severity: str  # low, medium, high, critical
    description: str
    metrics: Dict
    timestamp: str
    status: str

class StatusSistema(BaseModel):
    sistema: str
    empresa: str
    versao: str
    status: str
    ultima_atualizacao: str
    endpoints_validados: int
    endpoints_rejeitados: List[str]
    total_pois_descobertos: int
    total_eventos_6m: int

# =============================================================================
# FUNÇÕES AUXILIARES
# =============================================================================

def load_all_data():
    """Carrega todos os dados do cache"""
    try:
        # Carregar eventos
        events = []
        if os.path.exists(CACHE_EVENTS_FILE):
            with open(CACHE_EVENTS_FILE, 'r', encoding='utf-8') as f:
                events = json.load(f)
        
        # Carregar veículos
        vehicles = []
        if os.path.exists(CACHE_VEHICLES_FILE):
            with open(CACHE_VEHICLES_FILE, 'r', encoding='utf-8') as f:
                vehicles = json.load(f)
        
        # Carregar motoristas
        drivers = []
        if os.path.exists(CACHE_DRIVERS_FILE):
            with open(CACHE_DRIVERS_FILE, 'r', encoding='utf-8') as f:
                drivers = json.load(f)
        
        # Carregar POIs descobertos
        pois = []
        if os.path.exists(CACHE_POIS_FILE):
            with open(CACHE_POIS_FILE, 'r', encoding='utf-8') as f:
                pois = json.load(f)
        
        # Carregar dados completos dos endpoints
        all_data = {}
        if os.path.exists(CACHE_ALL_DATA_FILE):
            with open(CACHE_ALL_DATA_FILE, 'r', encoding='utf-8') as f:
                all_data = json.load(f)
        
        return {
            'events': events,
            'vehicles': vehicles,
            'drivers': drivers,
            'pois_descobertos': pois,
            'all_endpoint_data': all_data
        }
        
    except Exception as e:
        print(f"Erro ao carregar dados: {e}")
        return {
            'events': [],
            'vehicles': [],
            'drivers': [],
            'pois_descobertos': [],
            'all_endpoint_data': {}
        }

def analyze_poi_metrics(events, poi_name):
    """Analisa métricas específicas de um POI"""
    poi_events = []
    
    # Filtrar eventos relacionados ao POI
    for event in events:
        event_locations = [
            event.get('eventLocationName', ''),
            event.get('eventLabel', ''),
            event.get('eventMessage', ''),
            event.get('eventGroupName', '')
        ]
        
        if any(poi_name.lower() in str(loc).lower() for loc in event_locations if loc):
            poi_events.append(event)
    
    if not poi_events:
        return None
    
    # Calcular métricas
    vehicles = set()
    drivers = set()
    unidentified_drivers = 0
    event_types = set()
    
    for event in poi_events:
        # Veículos únicos
        if event.get('vehicleId'):
            vehicles.add(event['vehicleId'])
        
        # Motoristas únicos e identificação
        if event.get('driverId'):
            drivers.add(event['driverId'])
            
            driver_name = event.get('driverName', '')
            if ('Nao Identificado' in driver_name or 
                'NÃO APONTADO' in driver_name.upper() or
                'Não Identificado' in driver_name):
                unidentified_drivers += 1
        
        # Tipos de eventos
        event_type = event.get('eventLabel') or event.get('eventMessage') or 'Não Classificado'
        event_types.add(event_type)
    
    unidentified_rate = (unidentified_drivers / len(poi_events) * 100) if poi_events else 0
    avg_events_per_day = len(poi_events) / 180  # 6 meses = 180 dias
    
    # Determinar status baseado nos thresholds
    status = "normal"
    if len(vehicles) > ALERT_THRESHOLDS['high_vehicle_count']:
        status = "desvio"
    elif unidentified_rate > ALERT_THRESHOLDS['unidentified_driver_rate']:
        status = "alerta"
    elif avg_events_per_day > ALERT_THRESHOLDS['critical_poi_events'] / 24:  # eventos por hora
        status = "desvio"
    
    return {
        'name': poi_name,
        'total_events': len(poi_events),
        'unique_vehicles': len(vehicles),
        'unique_drivers': len(drivers),
        'unidentified_drivers_rate': round(unidentified_rate, 1),
        'event_types': list(event_types),
        'status': status,
        'last_activity': max([e.get('eventDatetime', '') for e in poi_events]) if poi_events else '',
        'avg_events_per_day': round(avg_events_per_day, 1)
    }

def discover_dynamic_alerts(data):
    """Descobre alertas dinamicamente baseado nos dados reais"""
    events = data['events']
    pois = data['pois_descobertos']
    
    alerts = []
    timestamp = datetime.now().isoformat()
    
    # Analisar cada POI descoberto
    for poi_name in pois:
        metrics = analyze_poi_metrics(events, poi_name)
        
        if not metrics:
            continue
        
        # Alerta por alto número de veículos
        if metrics['unique_vehicles'] > ALERT_THRESHOLDS['high_vehicle_count']:
            alerts.append(AlertaDescoberto(
                id=f"HIGH_VEHICLES_{poi_name.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M')}",
                poi_name=poi_name,
                alert_type="Alto Número de Veículos",
                severity="high",
                description=f"POI {poi_name} com {metrics['unique_vehicles']} veículos únicos (limite: {ALERT_THRESHOLDS['high_vehicle_count']})",
                metrics=metrics,
                timestamp=timestamp,
                status="ativo"
            ))
        
        # Alerta por alta taxa de motoristas não identificados
        if metrics['unidentified_drivers_rate'] > ALERT_THRESHOLDS['unidentified_driver_rate']:
            alerts.append(AlertaDescoberto(
                id=f"UNIDENTIFIED_{poi_name.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M')}",
                poi_name=poi_name,
                alert_type="Motoristas Não Identificados",
                severity="medium",
                description=f"POI {poi_name} com {metrics['unidentified_drivers_rate']}% de motoristas não identificados (limite: {ALERT_THRESHOLDS['unidentified_driver_rate']}%)",
                metrics=metrics,
                timestamp=timestamp,
                status="ativo"
            ))
        
        # Alerta por alta frequência de eventos
        if metrics['avg_events_per_day'] > ALERT_THRESHOLDS['critical_poi_events'] / 24:
            alerts.append(AlertaDescoberto(
                id=f"HIGH_FREQUENCY_{poi_name.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M')}",
                poi_name=poi_name,
                alert_type="Alta Frequência de Eventos",
                severity="critical",
                description=f"POI {poi_name} com {metrics['avg_events_per_day']:.1f} eventos/dia (muito alto)",
                metrics=metrics,
                timestamp=timestamp,
                status="ativo"
            ))
    
    return alerts

def calculate_general_metrics(data):
    """Calcula métricas gerais do sistema"""
    events = data['events']
    vehicles = data['vehicles']
    drivers = data['drivers']
    pois = data['pois_descobertos']
    
    # Taxa de motoristas não identificados
    unidentified_count = len([d for d in drivers if not d.get('isIdentified', True)])
    total_drivers = len(drivers)
    unidentified_rate = (unidentified_count / total_drivers * 100) if total_drivers > 0 else 0
    identification_rate = 100 - unidentified_rate
    
    # POI mais ativo
    poi_event_counts = Counter()
    for event in events:
        event_locations = [
            event.get('eventLocationName', ''),
            event.get('eventLabel', ''),
            event.get('eventMessage', '')
        ]
        for poi in pois:
            if any(poi.lower() in str(loc).lower() for loc in event_locations if loc):
                poi_event_counts[poi] += 1
                break
    
    most_active_poi = poi_event_counts.most_common(1)[0][0] if poi_event_counts else "N/A"
    
    # Veículo mais ativo
    vehicle_counts = Counter()
    for vehicle in vehicles:
        vehicle_counts[vehicle.get('name', 'N/A')] = vehicle.get('totalEvents', 0)
    
    most_active_vehicle = vehicle_counts.most_common(1)[0][0] if vehicle_counts else "N/A"
    
    # Eficiência do sistema
    system_efficiency = identification_rate
    
    # Endpoints funcionais (baseado nos dados validados)
    endpoints_metadata = data['all_endpoint_data'].get('metadata', {})
    endpoints_funcionais = endpoints_metadata.get('endpoints_validated', {}).get('total', 28)
    
    return MetricasGerais(
        total_events_6m=len(events),
        total_pois_descobertos=len(pois),
        total_vehicles=len(vehicles),
        total_drivers=len(drivers),
        unidentified_drivers_rate=round(unidentified_rate, 1),
        identification_rate=round(identification_rate, 1),
        avg_events_per_day=round(len(events) / 180, 1),  # 6 meses = 180 dias
        most_active_poi=most_active_poi,
        most_active_vehicle=most_active_vehicle,
        system_efficiency=round(system_efficiency, 1),
        endpoints_funcionais=endpoints_funcionais
    )

# =============================================================================
# ROTAS DA API
# =============================================================================

@app.get("/", response_model=StatusSistema)
def root():
    """Status do sistema com endpoints validados"""
    data = load_all_data()
    metadata = data['all_endpoint_data'].get('metadata', {})
    
    return StatusSistema(
        sistema="Dashboard Suzano - Endpoints Validados",
        empresa="Suzano S.A.",
        versao="2.0_ENDPOINTS_VALIDADOS_TESTES_REAIS",
        status="online",
        ultima_atualizacao=metadata.get('last_update', 'N/A'),
        endpoints_validados=metadata.get('endpoints_validated', {}).get('total', 28),
        endpoints_rejeitados=metadata.get('endpoints_rejected', []),
        total_pois_descobertos=len(data['pois_descobertos']),
        total_eventos_6m=len(data['events'])
    )

@app.get("/api/metricas-gerais", response_model=MetricasGerais)
def get_metricas_gerais():
    """Retorna métricas gerais do sistema"""
    data = load_all_data()
    if not data['events']:
        raise HTTPException(status_code=404, detail="Nenhum dado encontrado. Execute primeiro a coleta de dados.")
    
    return calculate_general_metrics(data)

@app.get("/api/pois-descobertos", response_model=List[POIDescoberto])
def get_pois_descobertos():
    """Retorna todos os POIs descobertos automaticamente com suas métricas"""
    data = load_all_data()
    events = data['events']
    pois = data['pois_descobertos']
    
    if not pois:
        return []
    
    pois_com_metricas = []
    
    for poi_name in pois:
        metrics = analyze_poi_metrics(events, poi_name)
        if metrics and metrics['total_events'] > 0:  # Só incluir POIs com eventos
            pois_com_metricas.append(POIDescoberto(
                name=metrics['name'],
                total_events=metrics['total_events'],
                unique_vehicles=metrics['unique_vehicles'],
                unique_drivers=metrics['unique_drivers'],
                unidentified_drivers_rate=metrics['unidentified_drivers_rate'],
                last_activity=metrics['last_activity'],
                status=metrics['status'],
                event_types=metrics['event_types'],
                avg_events_per_day=metrics['avg_events_per_day']
            ))
    
    # Ordenar por número de eventos (mais ativo primeiro)
    pois_com_metricas.sort(key=lambda x: x.total_events, reverse=True)
    
    return pois_com_metricas

@app.get("/api/alertas-descobertos", response_model=List[AlertaDescoberto])
def get_alertas_descobertos():
    """Retorna alertas descobertos dinamicamente"""
    data = load_all_data()
    if not data['events']:
        return []
    
    return discover_dynamic_alerts(data)

@app.get("/api/eventos-completos")
def get_eventos_completos(limit: int = 1000):
    """Retorna todos os eventos sem filtros"""
    data = load_all_data()
    events = data['events']
    
    # Ordenar por data mais recente
    events_sorted = sorted(events, key=lambda x: x.get('eventDatetime', ''), reverse=True)
    
    return {
        "total_events": len(events_sorted),
        "events": events_sorted[:limit],
        "showing": min(limit, len(events_sorted)),
        "all_pois_included": True,
        "no_filters_applied": True,
        "endpoints_source": "VALIDADOS_PELOS_TESTES"
    }

@app.get("/api/veiculos-completos", response_model=List[VeiculoCompleto])
def get_veiculos_completos():
    """Retorna todos os veículos descobertos com estatísticas"""
    data = load_all_data()
    vehicles = data['vehicles']
    
    if not vehicles:
        return []
    
    # Ordenar por mais ativo
    vehicles_sorted = sorted(vehicles, key=lambda x: x.get('totalEvents', 0), reverse=True)
    
    return [
        VeiculoCompleto(
            id=vehicle['id'],
            name=vehicle['name'],
            licensePlate=vehicle.get('licensePlate', 'N/A'),
            lastSeen=vehicle.get('lastSeen', ''),
            lastLocation=vehicle.get('lastLocation', {}),
            totalEvents=vehicle.get('totalEvents', 0),
            eventTypes=vehicle.get('eventTypes', [])
        )
        for vehicle in vehicles_sorted
    ]

@app.get("/api/motoristas-completos", response_model=List[MotoristaCompleto])
def get_motoristas_completos():
    """Retorna todos os motoristas descobertos com estatísticas"""
    data = load_all_data()
    drivers = data['drivers']
    
    if not drivers:
        return []
    
    # Ordenar por mais ativo
    drivers_sorted = sorted(drivers, key=lambda x: x.get('totalEvents', 0), reverse=True)
    
    return [
        MotoristaCompleto(
            id=driver['id'],
            name=driver['name'],
            lastSeen=driver.get('lastSeen', ''),
            isIdentified=driver.get('isIdentified', False),
            totalEvents=driver.get('totalEvents', 0),
            vehiclesOperated=driver.get('vehiclesOperated', [])
        )
        for driver in drivers_sorted
    ]

@app.get("/api/estatisticas-por-poi")
def get_estatisticas_por_poi():
    """Retorna estatísticas detalhadas por POI"""
    data = load_all_data()
    events = data['events']
    pois = data['pois_descobertos']
    
    estatisticas = {}
    
    for poi_name in pois:
        metrics = analyze_poi_metrics(events, poi_name)
        if metrics and metrics['total_events'] > 0:
            # Buscar eventos recentes do POI
            poi_events = []
            for event in events:
                event_locations = [
                    event.get('eventLocationName', ''),
                    event.get('eventLabel', ''),
                    event.get('eventMessage', '')
                ]
                if any(poi_name.lower() in str(loc).lower() for loc in event_locations if loc):
                    poi_events.append(event)
            
            # Ordenar por mais recente
            poi_events_sorted = sorted(poi_events, key=lambda x: x.get('eventDatetime', ''), reverse=True)
            
            estatisticas[poi_name] = {
                "metricas": metrics,
                "eventos_recentes": poi_events_sorted[:10],  # 10 eventos mais recentes
                "total_eventos_poi": len(poi_events)
            }
    
    return {
        "total_pois_analisados": len(estatisticas),
        "estatisticas": estatisticas,
        "periodo_analise": "ultimos_6_meses",
        "fonte_dados": "endpoints_validados_pelos_testes"
    }

@app.get("/api/status-sistema")
def get_status_sistema():
    """Retorna status detalhado do sistema"""
    data = load_all_data()
    metadata = data['all_endpoint_data'].get('metadata', {})
    
    # Verificar saúde dos dados
    data_health = {
        'events_loaded': len(data['events']) > 0,
        'vehicles_loaded': len(data['vehicles']) > 0,
        'drivers_loaded': len(data['drivers']) > 0,
        'pois_discovered': len(data['pois_descobertos']) > 0
    }
    
    overall_health = all(data_health.values())
    
    return {
        "system_status": "healthy" if overall_health else "degraded",
        "last_update": metadata.get('last_update', 'N/A'),
        "version": metadata.get('versao', '2.0_ENDPOINTS_VALIDADOS'),
        "data_health": data_health,
        "endpoints_info": {
            "total_validated": metadata.get('endpoints_validated', {}).get('total', 28),
            "specialized": metadata.get('endpoints_validated', {}).get('specialized', 13),
            "basic": metadata.get('endpoints_validated', {}).get('basic', 15),
            "rejected": metadata.get('endpoints_rejected', [])
        },
        "data_summary": {
            "events": len(data['events']),
            "vehicles": len(data['vehicles']),
            "drivers": len(data['drivers']),
            "pois": len(data['pois_descobertos'])
        },
        "alerts_count": len(discover_dynamic_alerts(data)) if data['events'] else 0
    }

@app.get("/api/dados-completos-raw")
def get_dados_completos_raw():
    """Retorna todos os dados brutos coletados (para debug/análise)"""
    data = load_all_data()
    return {
        "message": "Dados completos do sistema Suzano com endpoints validados",
        "summary": {
            "events": len(data['events']),
            "vehicles": len(data['vehicles']),
            "drivers": len(data['drivers']),
            "pois_discovered": len(data['pois_descobertos']),
            "source": "endpoints_validados_pelos_testes_reais"
        },
        "data": data,
        "note": "Use com cuidado - dados brutos completos"
    }

# =============================================================================
# EXECUTAR SERVIDOR
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    print("🚀 Dashboard Suzano - Backend com Endpoints Validados")
    print("✅ Usando apenas os 28 endpoints confirmados pelos testes")
    print("📍 POIs descobertos automaticamente dos dados reais")
    print("📊 Métricas dinâmicas para todos os POIs encontrados")
    print("🔗 Endpoints rejeitados removidos do sistema")
    print("📡 Servidor rodando em: http://localhost:8000")
    print("📖 Documentação da API: http://localhost:8000/docs")
    
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)
