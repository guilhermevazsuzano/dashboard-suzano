import requests
import json
import base64
from datetime import datetime, timedelta
import os
import urllib3
import time
from collections import Counter

# Desabilitar avisos SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# =============================================================================
# CREDENCIAIS SUZANO
# =============================================================================
CREARE_APP_CLIENT_ID = "56963"
CREARE_APP_CLIENT_SECRET = "1MSiBaH879w="
VALID_CUSTOMER_CHILD_ID = "39450"

OPENID_TOKEN_URL = "https://openid-provider.crearecloud.com.br/auth/v1/token"
FROTALOG_BASIC_API_URL = "https://api.crearecloud.com.br/frotalog/basic-services/v3"
FROTALOG_SPECIALIZED_API_URL = "https://api.crearecloud.com.br/frotalog/specialized-services/v3"

# Arquivos de controle
CACHE_DIR = "cache"
CACHE_EVENTS_FILE = f"{CACHE_DIR}/eventos_suzano_6m.json"
CACHE_VEHICLES_FILE = f"{CACHE_DIR}/veiculos_suzano.json"
CACHE_DRIVERS_FILE = f"{CACHE_DIR}/motoristas_suzano.json"
CACHE_POIS_FILE = f"{CACHE_DIR}/pois_descobertos.json"
CACHE_ALL_DATA_FILE = f"{CACHE_DIR}/todos_dados_endpoints.json"
CACHE_TIMESTAMP_FILE = f"{CACHE_DIR}/last_update_timestamp.json"

os.makedirs(CACHE_DIR, exist_ok=True)

# =============================================================================
# ENDPOINTS VALIDADOS PELOS TESTES REAIS - APENAS OS QUE FUNCIONAM
# =============================================================================
SPECIALIZED_ENDPOINTS_VALIDATED = {
    'customers': {
        'url': '/customers',
        'params': {},
        'validated': True
    },
    'customers_custom_columns': {
        'url': '/customers/custom-columns-definitions',
        'params': {'customerId': VALID_CUSTOMER_CHILD_ID},
        'validated': True
    },
    'customers_profile': {
        'url': '/customers/profile',
        'params': {'customerChildId': VALID_CUSTOMER_CHILD_ID},
        'validated': True
    },
    'events_by_page': {
        'url': '/events/by-page',
        'params': {},
        'validated': True,
        'note': 'Principal endpoint para eventos históricos'
    },
    'events_latest': {
        'url': '/events/latest',
        'params': {'customerChildIds': VALID_CUSTOMER_CHILD_ID},
        'validated': True
    },
    'events_approvals': {
        'url': '/events/approvals',
        'params': {'customerChildId': VALID_CUSTOMER_CHILD_ID},
        'validated': True,
        'note': 'Pode ter timeout - dividir em períodos menores'
    },
    'events_types': {
        'url': '/events/types',
        'params': {},
        'validated': True
    },
    'events_types_groups': {
        'url': '/events/types/groups',
        'params': {},
        'validated': True
    },
    'events_vehicle_charging': {
        'url': '/events/vehicle-charging',
        'params': {},
        'validated': True
    },
    'messages_default': {
        'url': '/messages/default',
        'params': {},
        'validated': True,
        'note': 'Novo endpoint validado pelos testes'
    },
    'working_hours': {
        'url': '/working-hours',
        'params': {},
        'validated': True
    },
    'working_hours_details': {
        'url': '/working-hours/details',
        'params': {},
        'validated': True
    },
    'pontos_notaveis': {
        'url': '/pontos-notaveis/by-updated',
        'params': {},
        'validated': True
    }
}

BASIC_ENDPOINTS_VALIDATED = {
    'drivers': {
        'url': '/drivers',
        'params': {},
        'paginated': True,
        'validated': True
    },
    'fences_embedded': {
        'url': '/fences/embeddedfences',
        'params': {'listCustomerChildId': VALID_CUSTOMER_CHILD_ID},
        'validated': True
    },
    'fences_remote': {
        'url': '/fences/remotefences',
        'params': {'listCustomerChildId': VALID_CUSTOMER_CHILD_ID},
        'validated': True
    },
    'fences_poi': {
        'url': '/fences/poi',
        'params': {'listCustomerChildId': VALID_CUSTOMER_CHILD_ID},
        'validated': True,
        'note': 'Principal fonte de POIs'
    },
    'fences_logistic': {
        'url': '/fences/logisticfences',
        'params': {'listCustomerChildId': VALID_CUSTOMER_CHILD_ID},
        'validated': True
    },
    'fences_speech': {
        'url': '/fences/speechfences',
        'params': {'listCustomerChildId': VALID_CUSTOMER_CHILD_ID},
        'validated': True
    },
    'infractions': {
        'url': '/infractions',
        'params': {},
        'paginated': True,
        'validated': True
    },
    'infractions_types': {
        'url': '/infractions/types',
        'params': {},
        'validated': True
    },
    'journeys': {
        'url': '/journeys',
        'params': {},
        'paginated': True,
        'validated': True
    },
    'tracking': {
        'url': '/tracking',
        'params': {},
        'validated': True,
        'note': 'Histórico de rastreamento'
    },
    'tracking_latest': {
        'url': '/tracking/latest',
        'params': {'customerId': VALID_CUSTOMER_CHILD_ID},
        'validated': True,
        'note': 'Posições atuais dos veículos'
    },
    'vehicles': {
        'url': '/vehicles',
        'params': {'customerId': VALID_CUSTOMER_CHILD_ID},
        'paginated': True,
        'validated': True
    },
    'vehicles_config': {
        'url': '/vehicles/config',
        'params': {},
        'validated': True,
        'note': 'Configurações dos veículos'
    },
    'vehicles_types': {
        'url': '/vehicles/types',
        'params': {},
        'validated': True
    }
}

def get_openid_token():
    """Obtém token OpenID Connect"""
    credentials = f"{CREARE_APP_CLIENT_ID}:{CREARE_APP_CLIENT_SECRET}"
    encoded_credentials = base64.b64encode(credentials.encode()).decode()
    
    headers = {
        "Authorization": f"Basic {encoded_credentials}",
        "Content-Type": "application/json"
    }
    payload = {"grant_type": "client_credentials"}
    
    try:
        print("🔐 Obtendo token de autenticação...")
        response = requests.post(OPENID_TOKEN_URL, headers=headers, json=payload, verify=False, timeout=30)
        response.raise_for_status()
        token_data = response.json()
        print("✅ Token obtido com sucesso!")
        return token_data.get('id_token')
    except Exception as e:
        print(f"❌ Erro na autenticação: {e}")
        return None

def get_last_update_timestamp():
    """Obtém timestamp da última atualização"""
    try:
        if os.path.exists(CACHE_TIMESTAMP_FILE):
            with open(CACHE_TIMESTAMP_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                last_update_str = data.get('last_update')
                if last_update_str:
                    return datetime.fromisoformat(last_update_str)
    except Exception as e:
        print(f"⚠️ Erro ao ler timestamp: {e}")
    
    return datetime.now() - timedelta(days=180)

def save_last_update_timestamp():
    """Salva timestamp da atualização atual"""
    timestamp_data = {
        'last_update': datetime.now().isoformat(),
        'empresa': 'Suzano',
        'customer_id': VALID_CUSTOMER_CHILD_ID,
        'versao': 'ENDPOINTS_VALIDADOS_TESTES_REAIS',
        'endpoints_funcionais': len(SPECIALIZED_ENDPOINTS_VALIDATED) + len(BASIC_ENDPOINTS_VALIDATED)
    }
    
    with open(CACHE_TIMESTAMP_FILE, 'w', encoding='utf-8') as f:
        json.dump(timestamp_data, f, indent=2, ensure_ascii=False)

def collect_specialized_endpoints_validated(token):
    """Coleta endpoints Specialized validados pelos testes"""
    headers = {"Authorization": f"Bearer {token}"}
    
    print("\n🔬 COLETANDO ENDPOINTS SPECIALIZED VALIDADOS")
    print("-" * 60)
    
    specialized_data = {}
    
    for endpoint_name, config in SPECIALIZED_ENDPOINTS_VALIDATED.items():
        print(f"📥 Coletando: {endpoint_name}")
        if config.get('note'):
            print(f"   ℹ️  {config['note']}")
        
        try:
            url = f"{FROTALOG_SPECIALIZED_API_URL}{config['url']}"
            params = config['params'].copy()
            
            # Tratamento especial para events_approvals (timeout conhecido)
            if endpoint_name == 'events_approvals':
                # Dividir em período menor para evitar timeout
                now = datetime.now()
                past = now - timedelta(days=7)
                params.update({
                    'fromDate': past.strftime('%Y-%m-%d'),
                    'toDate': now.strftime('%Y-%m-%d')
                })
                
                # Timeout específico para este endpoint
                try:
                    response = requests.get(url, headers=headers, params=params, verify=False, timeout=(10, 120))
                except requests.exceptions.Timeout:
                    print(f"   ⏱️  {endpoint_name}: Timeout - Pulando devido a volume de dados")
                    specialized_data[endpoint_name] = []
                    continue
            
            # Tratamento especial para working hours (adicionar timestamps se necessário)
            elif endpoint_name in ['working_hours', 'working_hours_details']:
                now = datetime.now()
                past = now - timedelta(days=7)
                params.update({
                    'fromTimestamp': past.isoformat(),
                    'toTimestamp': now.isoformat()
                })
                response = requests.get(url, headers=headers, params=params, verify=False, timeout=60)
            else:
                response = requests.get(url, headers=headers, params=params, verify=False, timeout=60)
            
            if response.status_code == 200:
                data = response.json()
                specialized_data[endpoint_name] = data
                count = len(data) if isinstance(data, list) else "OK"
                print(f"   ✅ {endpoint_name}: {count}")
            else:
                specialized_data[endpoint_name] = []
                print(f"   ❌ {endpoint_name}: Status {response.status_code}")
                
        except requests.exceptions.Timeout:
            print(f"   ⏱️  {endpoint_name}: Timeout - Dados muito grandes")
            specialized_data[endpoint_name] = []
        except Exception as e:
            print(f"   💥 Erro {endpoint_name}: {e}")
            specialized_data[endpoint_name] = []
        
        time.sleep(0.3)  # Rate limiting
    
    return specialized_data

def collect_basic_endpoints_validated(token):
    """Coleta endpoints Basic validados pelos testes"""
    headers = {"Authorization": f"Bearer {token}"}
    
    print("\n🔧 COLETANDO ENDPOINTS BASIC VALIDADOS")
    print("-" * 60)
    
    basic_data = {}
    
    for endpoint_name, config in BASIC_ENDPOINTS_VALIDATED.items():
        print(f"📥 Coletando: {endpoint_name}")
        if config.get('note'):
            print(f"   ℹ️  {config['note']}")
        
        try:
            url = f"{FROTALOG_BASIC_API_URL}{config['url']}"
            params = config['params'].copy()
            
            # Adicionar timestamps para endpoints que precisam
            if endpoint_name in ['infractions', 'journeys']:
                now = datetime.now()
                past = now - timedelta(days=30)
                params.update({
                    'customerChildIds': VALID_CUSTOMER_CHILD_ID,
                    'fromTimestamp': past.isoformat(),
                    'toTimestamp': now.isoformat()
                })
            
            if config.get('paginated', False):
                # Coleta paginada
                all_data = []
                page = 1
                
                while True:
                    page_params = params.copy()
                    page_params.update({'page': page, 'size': 1000})
                    
                    response = requests.get(url, headers=headers, params=page_params, verify=False, timeout=60)
                    
                    if response.status_code == 200:
                        data = response.json()
                        
                        if isinstance(data, dict) and 'content' in data:
                            content = data['content']
                            if not content:
                                break
                            all_data.extend(content)
                            if data.get('last', False) or len(content) < 1000:
                                break
                            page += 1
                        elif isinstance(data, list):
                            if not data:
                                break
                            all_data.extend(data)
                            if len(data) < 1000:
                                break
                            page += 1
                        else:
                            all_data = data
                            break
                    else:
                        print(f"   ❌ Erro na página {page}: Status {response.status_code}")
                        break
                
                basic_data[endpoint_name] = all_data
                print(f"   ✅ {endpoint_name}: {len(all_data)} registros")
            else:
                # Coleta simples
                response = requests.get(url, headers=headers, params=params, verify=False, timeout=60)
                
                if response.status_code == 200:
                    data = response.json()
                    basic_data[endpoint_name] = data
                    count = len(data) if isinstance(data, list) else "OK"
                    print(f"   ✅ {endpoint_name}: {count}")
                else:
                    basic_data[endpoint_name] = []
                    print(f"   ❌ {endpoint_name}: Status {response.status_code}")
                    
        except Exception as e:
            print(f"   💥 Erro {endpoint_name}: {e}")
            basic_data[endpoint_name] = []
        
        time.sleep(0.3)  # Rate limiting
    
    return basic_data

def collect_events_6_months_validated(token):
    """Coleta eventos usando endpoint validado /events/by-page"""
    headers = {"Authorization": f"Bearer {token}"}
    
    print("\n📅 COLETANDO EVENTOS DOS ÚLTIMOS 6 MESES")
    print("🔗 Usando endpoint validado: /events/by-page")
    print("-" * 60)
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=180)  # 6 meses
    
    print(f"📊 Período: {start_date.strftime('%d/%m/%Y')} até {end_date.strftime('%d/%m/%Y')}")
    print("🔓 SEM FILTROS - Coletando TODOS os tipos de eventos e POIs")
    
    all_events = []
    current_start = start_date
    
    while current_start < end_date:
        # Intervalos de 7 dias para evitar timeout
        current_end = min(current_start + timedelta(days=7), end_date)
        
        from_timestamp = current_start.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
        to_timestamp = current_end.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
        
        print(f"🔍 Intervalo: {current_start.strftime('%d/%m/%Y')} - {current_end.strftime('%d/%m/%Y')}")
        
        # Coleta paginada completa
        page = 1
        while True:
            params = {
                'fromTimestamp': from_timestamp,
                'toTimestamp': to_timestamp,
                'customerChildIds': [int(VALID_CUSTOMER_CHILD_ID)],
                'pageSize': 1000,
                'page': page,
                'sort': 'ASC',
                'isDetailed': True
                # SEM FILTROS DE POI OU TIPO DE EVENTO!
            }
            
            try:
                response = requests.get(
                    f"{FROTALOG_SPECIALIZED_API_URL}/events/by-page",
                    headers=headers,
                    params=params,
                    verify=False,
                    timeout=60
                )
                
                if response.status_code == 200:
                    events_data = response.json()
                    events = events_data.get('content', [])
                    
                    if not events:
                        break
                    
                    all_events.extend(events)
                    print(f"   📄 Página {page}: +{len(events)} eventos (Total: {len(all_events)})")
                    
                    if events_data.get('last', False) or len(events) < 1000:
                        break
                    
                    page += 1
                else:
                    print(f"   ❌ Erro na página {page}: Status {response.status_code}")
                    break
                    
            except Exception as e:
                print(f"   💥 Erro na página {page}: {e}")
                break
            
            time.sleep(0.3)
        
        current_start = current_end + timedelta(days=1)
        time.sleep(0.5)
    
    print(f"\n🚀 TOTAL DE EVENTOS COLETADOS: {len(all_events):,}")
    return all_events

def discover_all_pois_validated(all_data):
    """Descobre POIs usando apenas endpoints validados"""
    print("\n📍 DESCOBRINDO POIs DOS ENDPOINTS VALIDADOS")
    print("-" * 60)
    
    pois_discovered = set()
    
    # POIs dos fences validados
    fence_types = ['fences_poi', 'fences_embedded', 'fences_remote', 'fences_logistic', 'fences_speech']
    for fence_type in fence_types:
        fences = all_data.get('basic_endpoints', {}).get(fence_type, [])
        if isinstance(fences, list):
            for fence in fences:
                if isinstance(fence, dict):
                    name = fence.get('name') or fence.get('description') or fence.get('label')
                    if name and len(name) > 2:
                        # Limpar POI name
                        poi_clean = name.strip()
                        if not any(skip in poi_clean.lower() for skip in ['não', 'nao', 'unknown', 'n/a', 'test']):
                            pois_discovered.add(poi_clean)
    
    # POIs dos eventos
    events = all_data.get('events', [])
    for event in events:
        if isinstance(event, dict):
            poi_fields = ['eventLocationName', 'eventLabel', 'eventMessage', 'eventGroupName']
            for field in poi_fields:
                poi_name = event.get(field)
                if poi_name and isinstance(poi_name, str) and len(poi_name) > 2:
                    poi_clean = poi_name.strip()
                    if not any(skip in poi_clean.lower() for skip in ['não', 'nao', 'unknown', 'n/a', 'test']):
                        pois_discovered.add(poi_clean)
    
    # POIs dos pontos notáveis validados
    pontos_notaveis = all_data.get('specialized_endpoints', {}).get('pontos_notaveis', [])
    if isinstance(pontos_notaveis, list):
        for ponto in pontos_notaveis:
            if isinstance(ponto, dict):
                name = ponto.get('name') or ponto.get('description')
                if name and len(name) > 2:
                    poi_clean = name.strip()
                    if not any(skip in poi_clean.lower() for skip in ['não', 'nao', 'unknown', 'n/a', 'test']):
                        pois_discovered.add(poi_clean)
    
    pois_list = sorted(list(pois_discovered))
    
    print(f"🎯 DESCOBERTOS {len(pois_list)} POIs ÚNICOS:")
    for i, poi in enumerate(pois_list[:15], 1):
        print(f"   {i:2d}. {poi}")
    
    if len(pois_list) > 15:
        print(f"   ... e mais {len(pois_list) - 15} POIs")
    
    return pois_list

def extract_vehicles_drivers_from_events(events):
    """Extrai veículos e motoristas únicos dos eventos"""
    vehicles = {}
    drivers = {}
    
    for event in events:
        # Veículos
        if event.get('vehicleId'):
            vehicle_id = event['vehicleId']
            if vehicle_id not in vehicles:
                vehicle_name = event.get('vehicleName', f'Veículo {vehicle_id}')
                license_plate = vehicle_name.split(' ')[0] if vehicle_name else f'PLACA-{vehicle_id}'
                
                vehicles[vehicle_id] = {
                    'id': vehicle_id,
                    'name': vehicle_name,
                    'licensePlate': license_plate,
                    'lastSeen': event.get('eventDatetime', ''),
                    'lastLocation': {
                        'latitude': event.get('eventLatitude'),
                        'longitude': event.get('eventLongitude')
                    },
                    'totalEvents': 1,
                    'eventTypes': set([event.get('eventLabel', 'N/A')])
                }
            else:
                vehicles[vehicle_id]['totalEvents'] += 1
                vehicles[vehicle_id]['eventTypes'].add(event.get('eventLabel', 'N/A'))
                # Atualizar última posição
                if event.get('eventDatetime', '') > vehicles[vehicle_id]['lastSeen']:
                    vehicles[vehicle_id]['lastSeen'] = event.get('eventDatetime', '')
                    vehicles[vehicle_id]['lastLocation'] = {
                        'latitude': event.get('eventLatitude'),
                        'longitude': event.get('eventLongitude')
                    }
        
        # Motoristas
        if event.get('driverId'):
            driver_id = event['driverId']
            if driver_id not in drivers:
                driver_name = event.get('driverName', f'Motorista {driver_id}')
                
                drivers[driver_id] = {
                    'id': driver_id,
                    'name': driver_name,
                    'lastSeen': event.get('eventDatetime', ''),
                    'isIdentified': not ('Nao Identificado' in driver_name or 'NÃO APONTADO' in driver_name.upper()),
                    'totalEvents': 1,
                    'vehiclesOperated': set([event.get('vehicleName', 'N/A')])
                }
            else:
                drivers[driver_id]['totalEvents'] += 1
                drivers[driver_id]['vehiclesOperated'].add(event.get('vehicleName', 'N/A'))
                if event.get('eventDatetime', '') > drivers[driver_id]['lastSeen']:
                    drivers[driver_id]['lastSeen'] = event.get('eventDatetime', '')
    
    # Converter sets para listas para serialização JSON
    for vehicle in vehicles.values():
        vehicle['eventTypes'] = list(vehicle['eventTypes'])
    
    for driver in drivers.values():
        driver['vehiclesOperated'] = list(driver['vehiclesOperated'])
    
    return list(vehicles.values()), list(drivers.values())

def load_existing_data():
    """Carrega dados existentes do cache"""
    events = []
    vehicles = []
    drivers = []
    all_endpoints_data = {}
    
    try:
        if os.path.exists(CACHE_EVENTS_FILE):
            with open(CACHE_EVENTS_FILE, 'r', encoding='utf-8') as f:
                events = json.load(f)
        
        if os.path.exists(CACHE_VEHICLES_FILE):
            with open(CACHE_VEHICLES_FILE, 'r', encoding='utf-8') as f:
                vehicles = json.load(f)
        
        if os.path.exists(CACHE_DRIVERS_FILE):
            with open(CACHE_DRIVERS_FILE, 'r', encoding='utf-8') as f:
                drivers = json.load(f)
        
        if os.path.exists(CACHE_ALL_DATA_FILE):
            with open(CACHE_ALL_DATA_FILE, 'r', encoding='utf-8') as f:
                all_endpoints_data = json.load(f)
                
    except Exception as e:
        print(f"⚠️ Erro ao carregar dados existentes: {e}")
    
    return events, vehicles, drivers, all_endpoints_data

def merge_and_deduplicate_events(existing_events, new_events):
    """Combina eventos existentes com novos, removendo duplicatas"""
    # Limpar e padronizar dados
    for event_list in [existing_events, new_events]:
        for event in event_list:
            if not event.get('eventLabel'):
                event['eventLabel'] = event.get('eventMessage', 'Evento Não Classificado')
            if not event.get('vehicleName'):
                event['vehicleName'] = f"Veículo {event.get('vehicleId', 'Desconhecido')}"
            if not event.get('driverName'):
                event['driverName'] = f"Motorista {event.get('driverId', 'Não Identificado')}"
    
    # Merge por ID único
    existing_by_id = {event.get('eventId'): event for event in existing_events if event.get('eventId')}
    
    for event in new_events:
        event_id = event.get('eventId')
        if event_id:
            existing_by_id[event_id] = event
    
    # Ordenar por data mais recente e filtrar últimos 6 meses
    merged_events = list(existing_by_id.values())
    merged_events.sort(key=lambda x: x.get('eventDatetime', ''), reverse=True)
    
    cutoff_date = datetime.now() - timedelta(days=180)
    cutoff_str = cutoff_date.strftime('%Y-%m-%d')
    
    filtered_events = [
        event for event in merged_events
        if event.get('eventDatetime', '')[:10] >= cutoff_str
    ]
    
    return filtered_events

def update_data_with_validated_endpoints():
    """Atualiza dados usando apenas endpoints validados pelos testes"""
    print("🚀 SISTEMA SUZANO - ENDPOINTS VALIDADOS PELOS TESTES REAIS")
    print("✅ 14 Specialized + 14 Basic = 28 endpoints confirmados como funcionais")
    print("❌ 3 endpoints rejeitados pelos testes (não serão usados)")
    print("🔓 SEM FILTROS - Descobrindo TODOS os POIs automaticamente")
    print("=" * 80)
    
    token = get_openid_token()
    if not token:
        return False
    
    last_update = get_last_update_timestamp()
    now = datetime.now()
    
    if last_update < now - timedelta(days=180):
        start_date = now - timedelta(days=180)
        print(f"🆕 Primeira atualização - buscando últimos 6 meses")
        is_full_update = True
    else:
        start_date = last_update
        print(f"🔄 Atualização incremental desde {start_date.strftime('%Y-%m-%d %H:%M:%S')}")
        is_full_update = False
    
    # Carregar dados existentes
    existing_events, existing_vehicles, existing_drivers, existing_all_data = load_existing_data()
    print(f"📊 Dados existentes: {len(existing_events)} eventos, {len(existing_vehicles)} veículos, {len(existing_drivers)} motoristas")
    
    # Coleta usando apenas endpoints validados
    specialized_data = collect_specialized_endpoints_validated(token)
    basic_data = collect_basic_endpoints_validated(token)
    
    # Coletar eventos - full ou incremental
    if is_full_update:
        events_data = collect_events_6_months_validated(token)
    else:
        # Para atualização incremental, coletar apenas eventos recentes
        print(f"\n📅 ATUALIZAÇÃO INCREMENTAL DE EVENTOS")
        print(f"🔍 Período: {start_date.strftime('%d/%m/%Y')} até {now.strftime('%d/%m/%Y')}")
        
        headers = {"Authorization": f"Bearer {token}"}
        from_timestamp = start_date.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
        to_timestamp = now.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
        
        new_events = []
        page = 1
        
        while True:
            params = {
                'fromTimestamp': from_timestamp,
                'toTimestamp': to_timestamp,
                'customerChildIds': [int(VALID_CUSTOMER_CHILD_ID)],
                'pageSize': 1000,
                'page': page,
                'sort': 'ASC',
                'isDetailed': True
            }
            
            try:
                response = requests.get(
                    f"{FROTALOG_SPECIALIZED_API_URL}/events/by-page",
                    headers=headers,
                    params=params,
                    verify=False,
                    timeout=60
                )
                
                if response.status_code == 200:
                    events_data_response = response.json()
                    events = events_data_response.get('content', [])
                    
                    if not events:
                        break
                    
                    new_events.extend(events)
                    print(f"   📄 Página {page}: +{len(events)} novos eventos (Total: {len(new_events)})")
                    
                    if events_data_response.get('last', False) or len(events) < 1000:
                        break
                    
                    page += 1
                else:
                    break
                    
            except Exception as e:
                print(f"   💥 Erro: {e}")
                break
            
            time.sleep(0.3)
        
        # Merge com eventos existentes
        events_data = merge_and_deduplicate_events(existing_events, new_events)
        print(f"📊 Eventos após merge: {len(events_data)} (novos: {len(new_events)})")
    
    # Extrair veículos e motoristas
    vehicles, drivers = extract_vehicles_drivers_from_events(events_data)
    
    # Estrutura completa com endpoints validados
    all_data = {
        'events': events_data,
        'basic_endpoints': basic_data,
        'specialized_endpoints': specialized_data,
        'metadata': {
            'last_update': datetime.now().isoformat(),
            'customer_id': VALID_CUSTOMER_CHILD_ID,
            'empresa': 'Suzano S.A.',
            'versao': 'ENDPOINTS_VALIDADOS_PELOS_TESTES',
            'update_type': 'FULL' if is_full_update else 'INCREMENTAL',
            'endpoints_validated': {
                'specialized': len(SPECIALIZED_ENDPOINTS_VALIDATED),
                'basic': len(BASIC_ENDPOINTS_VALIDATED),
                'total': len(SPECIALIZED_ENDPOINTS_VALIDATED) + len(BASIC_ENDPOINTS_VALIDATED)
            },
            'endpoints_rejected': [
                '/messages/12345 (Erro 400)',
                '/traffic-tickets (Erro 400)', 
                '/vehicles/config-details (Acesso Negado)'
            ],
            'total_events': len(events_data),
            'total_vehicles': len(vehicles),
            'total_drivers': len(drivers)
        }
    }
    
    # Descobrir POIs usando endpoints validados
    pois_discovered = discover_all_pois_validated(all_data)
    all_data['pois_descobertos'] = pois_discovered
    
    # Estatísticas adicionais
    unidentified_drivers = len([d for d in drivers if not d.get('isIdentified', True)])
    identification_rate = ((len(drivers) - unidentified_drivers) / len(drivers) * 100) if drivers else 0
    
    # POI mais ativo
    poi_counts = Counter()
    for event in events_data:
        event_locations = [
            event.get('eventLocationName', ''),
            event.get('eventLabel', ''),
            event.get('eventMessage', '')
        ]
        for poi in pois_discovered:
            if any(poi.lower() in str(loc).lower() for loc in event_locations):
                poi_counts[poi] += 1
                break
    
    most_active_poi = poi_counts.most_common(1)[0][0] if poi_counts else 'N/A'
    
    # Atualizar metadata com estatísticas
    all_data['statistics'] = {
        'identification_rate': round(identification_rate, 1),
        'unidentified_drivers_count': unidentified_drivers,
        'most_active_poi': most_active_poi,
        'avg_events_per_day': round(len(events_data) / 180, 1),
        'unique_event_types': len(set(e.get('eventLabel', 'N/A') for e in events_data))
    }
    
    # Salvar arquivos
    print(f"\n💾 SALVANDO DADOS NO CACHE")
    
    with open(CACHE_EVENTS_FILE, 'w', encoding='utf-8') as f:
        json.dump(events_data, f, ensure_ascii=False, indent=2, default=str)
    
    with open(CACHE_VEHICLES_FILE, 'w', encoding='utf-8') as f:
        json.dump(vehicles, f, ensure_ascii=False, indent=2, default=str)
    
    with open(CACHE_DRIVERS_FILE, 'w', encoding='utf-8') as f:
        json.dump(drivers, f, ensure_ascii=False, indent=2, default=str)
    
    with open(CACHE_POIS_FILE, 'w', encoding='utf-8') as f:
        json.dump(pois_discovered, f, ensure_ascii=False, indent=2, default=str)
    
    with open(CACHE_ALL_DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2, default=str)
    
    save_last_update_timestamp()
    
    print(f"✅ COLETA COM ENDPOINTS VALIDADOS CONCLUÍDA!")
    print(f"📊 Dados finais:")
    print(f" • Eventos (6 meses): {len(events_data):,}")
    print(f" • Veículos únicos: {len(vehicles)}")
    print(f" • Motoristas únicos: {len(drivers)}")
    print(f" • POIs descobertos: {len(pois_discovered)}")
    print(f" • Taxa identificação: {identification_rate:.1f}%")
    print(f" • POI mais ativo: {most_active_poi}")
    print(f" • Endpoints Specialized: {len(specialized_data)}")
    print(f" • Endpoints Basic: {len(basic_data)}")
    print(f"💾 Cache salvo em: {CACHE_DIR}/")
    
    return True

if __name__ == "__main__":
    print("🏢 SUZANO - Sistema com Endpoints Validados pelos Testes Reais")
    print("✅ Usando apenas endpoints confirmados como funcionais")
    print("🔒 SSL verification desabilitada para ambiente corporativo")
    print("🔓 Descoberta automática de POIs SEM FILTROS")
    print()
    
    sucesso = update_data_with_validated_endpoints()
    if sucesso:
        print("\n🎉 Sistema atualizado com endpoints validados!")
        print("📍 Todos os POIs descobertos automaticamente!")
        print("⚡ Pronto para uso com backend e dashboard!")
    else:
        print("\n❌ Erro na atualização")
