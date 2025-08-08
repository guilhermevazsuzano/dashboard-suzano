import requests
import pandas as pd
import json
import base64
from datetime import datetime, timedelta
import urllib3
import time
from collections import Counter

# Desabilitar avisos SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# =============================================================================
# CONFIGURAÇÕES SUZANO - ENDPOINTS VALIDADOS
# =============================================================================
CREARE_APP_CLIENT_ID = "56963"
CREARE_APP_CLIENT_SECRET = "1MSiBaH879w="
VALID_CUSTOMER_CHILD_ID = "39450"

OPENID_TOKEN_URL = "https://openid-provider.crearecloud.com.br/auth/v1/token"
FROTALOG_BASIC_API_URL = "https://api.crearecloud.com.br/frotalog/basic-services/v3"
FROTALOG_SPECIALIZED_API_URL = "https://api.crearecloud.com.br/frotalog/specialized-services/v3"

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
        response = requests.post(OPENID_TOKEN_URL, headers=headers, json=payload, verify=False)
        response.raise_for_status()
        token_data = response.json()
        print("✅ Token obtido com sucesso!")
        return token_data.get('id_token')
    except Exception as e:
        print(f"❌ Erro na autenticação: {e}")
        return None

def descobrir_todos_pois_validados(token):
    """Descobre POIs usando apenas endpoints validados pelos testes"""
    headers = {"Authorization": f"Bearer {token}"}
    pois_descobertos = set()
    
    print("🔍 Descobrindo POIs dos endpoints validados pelos testes...")
    
    # 1. POIs dos fences validados
    fence_endpoints = {
        '/fences/poi': 'Principal fonte de POIs',
        '/fences/embeddedfences': 'Cercas embarcadas', 
        '/fences/remotefences': 'Cercas remotas',
        '/fences/logisticfences': 'Cercas logísticas',
        '/fences/speechfences': 'Cercas de áudio'
    }
    
    for endpoint, description in fence_endpoints.items():
        try:
            print(f"   📥 Coletando: {endpoint} ({description})")
            response = requests.get(
                f"{FROTALOG_BASIC_API_URL}{endpoint}",
                headers=headers,
                params={'listCustomerChildId': VALID_CUSTOMER_CHILD_ID},
                verify=False,
                timeout=60
            )
            
            if response.status_code == 200:
                fences = response.json()
                if isinstance(fences, list):
                    for fence in fences:
                        if isinstance(fence, dict):
                            name = fence.get('name') or fence.get('description') or fence.get('label')
                            if name and len(name) > 2:
                                poi_clean = name.strip()
                                # Filtrar POIs válidos
                                if not any(skip in poi_clean.lower() for skip in ['test', 'teste', 'não', 'nao', 'unknown']):
                                    pois_descobertos.add(poi_clean)
                
                print(f"      ✅ {len(fences)} cercas encontradas")
            else:
                print(f"      ❌ Status {response.status_code}")
                
        except Exception as e:
            print(f"      💥 Erro: {e}")
        
        time.sleep(0.3)
    
    # 2. POIs dos eventos recentes (endpoint validado)
    try:
        print(f"   📥 Coletando POIs dos eventos recentes...")
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=7)  # Últimos 7 dias para descoberta rápida
        
        from_timestamp = start_date.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
        to_timestamp = end_date.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
        
        params = {
            'fromTimestamp': from_timestamp,
            'toTimestamp': to_timestamp,
            'customerChildIds': [int(VALID_CUSTOMER_CHILD_ID)],
            'pageSize': 1000,
            'page': 1,
            'isDetailed': True
        }
        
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
            
            for event in events:
                poi_fields = [
                    'eventLocationName', 'eventLabel', 'eventMessage', 
                    'eventGroupName', 'poiName', 'locationName'
                ]
                
                for field in poi_fields:
                    poi_value = event.get(field)
                    if poi_value and isinstance(poi_value, str) and len(poi_value) > 2:
                        poi_clean = poi_value.strip()
                        if not any(skip in poi_clean.lower() for skip in ['não', 'nao', 'unknown', 'n/a', 'test']):
                            pois_descobertos.add(poi_clean)
            
            print(f"      ✅ {len(events)} eventos analisados")
        else:
            print(f"      ❌ Status {response.status_code}")
            
    except Exception as e:
        print(f"      💥 Erro: {e}")
    
    # 3. POIs dos pontos notáveis (endpoint validado)
    try:
        print(f"   📥 Coletando pontos notáveis...")
        
        response = requests.get(
            f"{FROTALOG_SPECIALIZED_API_URL}/pontos-notaveis/by-updated",
            headers=headers,
            verify=False,
            timeout=60
        )
        
        if response.status_code == 200:
            pontos = response.json()
            if isinstance(pontos, list):
                for ponto in pontos:
                    if isinstance(ponto, dict):
                        name = ponto.get('name') or ponto.get('description')
                        if name and len(name) > 2:
                            poi_clean = name.strip()
                            if not any(skip in poi_clean.lower() for skip in ['test', 'teste', 'não', 'nao']):
                                pois_descobertos.add(poi_clean)
            
            print(f"      ✅ {len(pontos) if isinstance(pontos, list) else 'OK'} pontos encontrados")
        else:
            print(f"      ❌ Status {response.status_code}")
            
    except Exception as e:
        print(f"      💥 Erro: {e}")
    
    return sorted(list(pois_descobertos))

def coletar_dados_otimizado_dashboard(token):
    """Coleta dados otimizada para dashboard usando endpoints validados"""
    headers = {"Authorization": f"Bearer {token}"}
    
    print(f"\n📅 COLETANDO DADOS OTIMIZADOS PARA DASHBOARD")
    print("🔗 Usando apenas endpoints validados pelos testes")
    print("-" * 60)
    
    # Período otimizado: últimos 30 dias para dashboard responsivo
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)
    
    print(f"📊 Período: {start_date.strftime('%d/%m/%Y')} até {end_date.strftime('%d/%m/%Y')}")
    
    from_timestamp = start_date.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
    to_timestamp = end_date.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
    
    all_events = []
    page = 1
    
    print("🔓 SEM FILTROS - Coletando TODOS os tipos de eventos")
    
    while True:
        params = {
            'fromTimestamp': from_timestamp,
            'toTimestamp': to_timestamp,
            'customerChildIds': [int(VALID_CUSTOMER_CHILD_ID)],
            'pageSize': 1000,
            'page': page,
            'sort': 'DESC',  # Mais recentes primeiro
            'isDetailed': True
            # SEM FILTROS DE POI OU TIPO!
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
                print(f"   ❌ Erro página {page}: Status {response.status_code}")
                break
                
        except Exception as e:
            print(f"   💥 Erro página {page}: {e}")
            break
        
        time.sleep(0.3)
    
    print(f"\n📊 TOTAL DE EVENTOS COLETADOS: {len(all_events):,}")
    return all_events

def coletar_endpoints_basic_otimizado(token):
    """Coleta endpoints Basic mais importantes para dashboard"""
    headers = {"Authorization": f"Bearer {token}"}
    
    print(f"\n🔧 COLETANDO ENDPOINTS BASIC ESSENCIAIS")
    print("-" * 60)
    
    # Endpoints essenciais para dashboard
    essential_endpoints = {
        'vehicles': {
            'url': '/vehicles',
            'params': {'customerId': VALID_CUSTOMER_CHILD_ID},
            'paginated': True,
            'description': 'Lista de veículos'
        },
        'drivers': {
            'url': '/drivers',
            'params': {},
            'paginated': True,
            'description': 'Lista de motoristas'
        },
        'vehicles_types': {
            'url': '/vehicles/types',
            'params': {},
            'paginated': False,
            'description': 'Tipos de veículos'
        },
        'fences_poi': {
            'url': '/fences/poi',
            'params': {'listCustomerChildId': VALID_CUSTOMER_CHILD_ID},
            'paginated': False,
            'description': 'POIs principais'
        },
        'tracking_latest': {
            'url': '/tracking/latest',
            'params': {'customerId': VALID_CUSTOMER_CHILD_ID},
            'paginated': False,
            'description': 'Posições atuais'
        }
    }
    
    basic_data = {}
    
    for endpoint_name, config in essential_endpoints.items():
        print(f"📥 Coletando: {endpoint_name} ({config['description']})")
        
        try:
            url = f"{FROTALOG_BASIC_API_URL}{config['url']}"
            params = config['params'].copy()
            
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
        
        time.sleep(0.3)
    
    return basic_data

def processar_dados_para_dashboard(events, basic_data, pois_descobertos):
    """Processa dados para otimizar dashboard"""
    print(f"\n⚙️ PROCESSANDO DADOS PARA DASHBOARD")
    print("-" * 60)
    
    # Extrair veículos e motoristas dos eventos
    vehicles = {}
    drivers = {}
    
    for event in events:
        # Veículos
        if event.get('vehicleId'):
            vehicle_id = event['vehicleId']
            if vehicle_id not in vehicles:
                vehicle_name = event.get('vehicleName', f'Veículo {vehicle_id}')
                vehicles[vehicle_id] = {
                    'id': vehicle_id,
                    'name': vehicle_name,
                    'licensePlate': vehicle_name.split(' ')[0] if vehicle_name else f'PLACA-{vehicle_id}',
                    'lastSeen': event.get('eventDatetime', ''),
                    'totalEvents': 0,
                    'eventTypes': set(),
                    'lastLocation': {
                        'latitude': event.get('eventLatitude'),
                        'longitude': event.get('eventLongitude')
                    }
                }
            
            vehicles[vehicle_id]['totalEvents'] += 1
            vehicles[vehicle_id]['eventTypes'].add(event.get('eventLabel', 'N/A'))
            
            # Atualizar última posição se for mais recente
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
                    'isIdentified': not ('Nao Identificado' in driver_name or 'NÃO APONTADO' in driver_name.upper()),
                    'lastSeen': event.get('eventDatetime', ''),
                    'totalEvents': 0,
                    'vehiclesOperated': set()
                }
            
            drivers[driver_id]['totalEvents'] += 1
            if event.get('vehicleName'):
                drivers[driver_id]['vehiclesOperated'].add(event['vehicleName'])
            
            if event.get('eventDatetime', '') > drivers[driver_id]['lastSeen']:
                drivers[driver_id]['lastSeen'] = event.get('eventDatetime', '')
    
    # Converter sets para listas
    for vehicle in vehicles.values():
        vehicle['eventTypes'] = list(vehicle['eventTypes'])
    
    for driver in drivers.values():
        driver['vehiclesOperated'] = list(driver['vehiclesOperated'])
    
    # Estatísticas dos POIs
    poi_stats = {}
    for poi_name in pois_descobertos:
        poi_events = []
        for event in events:
            event_locations = [
                event.get('eventLocationName', ''),
                event.get('eventLabel', ''),
                event.get('eventMessage', '')
            ]
            if any(poi_name.lower() in str(loc).lower() for loc in event_locations if loc):
                poi_events.append(event)
        
        if poi_events:
            vehicles_poi = set()
            drivers_poi = set()
            unidentified = 0
            
            for event in poi_events:
                if event.get('vehicleId'):
                    vehicles_poi.add(event['vehicleId'])
                if event.get('driverId'):
                    drivers_poi.add(event['driverId'])
                    driver_name = event.get('driverName', '')
                    if 'Nao Identificado' in driver_name or 'NÃO APONTADO' in driver_name.upper():
                        unidentified += 1
            
            unidentified_rate = (unidentified / len(poi_events) * 100) if poi_events else 0
            
            poi_stats[poi_name] = {
                'total_events': len(poi_events),
                'unique_vehicles': len(vehicles_poi),
                'unique_drivers': len(drivers_poi),
                'unidentified_rate': round(unidentified_rate, 1),
                'avg_events_per_day': round(len(poi_events) / 30, 1)  # 30 dias
            }
    
    # Estatísticas gerais
    unidentified_drivers = len([d for d in drivers.values() if not d['isIdentified']])
    identification_rate = ((len(drivers) - unidentified_drivers) / len(drivers) * 100) if drivers else 0
    
    # POI mais ativo
    poi_counts = Counter()
    for event in events:
        event_locations = [
            event.get('eventLocationName', ''),
            event.get('eventLabel', ''),
            event.get('eventMessage', '')
        ]
        for poi in pois_descobertos:
            if any(poi.lower() in str(loc).lower() for loc in event_locations if loc):
                poi_counts[poi] += 1
                break
    
    most_active_poi = poi_counts.most_common(1)[0][0] if poi_counts else 'N/A'
    
    print(f"✅ Processamento concluído:")
    print(f"   • Veículos únicos: {len(vehicles)}")
    print(f"   • Motoristas únicos: {len(drivers)}")
    print(f"   • POIs com atividade: {len(poi_stats)}")
    print(f"   • Taxa identificação: {identification_rate:.1f}%")
    print(f"   • POI mais ativo: {most_active_poi}")
    
    return {
        'vehicles': list(vehicles.values()),
        'drivers': list(drivers.values()),
        'poi_stats': poi_stats,
        'general_stats': {
            'identification_rate': round(identification_rate, 1),
            'unidentified_drivers_count': unidentified_drivers,
            'most_active_poi': most_active_poi,
            'avg_events_per_day': round(len(events) / 30, 1),
            'unique_event_types': len(set(e.get('eventLabel', 'N/A') for e in events))
        }
    }

def exportar_dados_dashboard_completo():
    """Extrai dados completos otimizados para dashboard"""
    print("🚀 SUZANO - EXTRAÇÃO OTIMIZADA PARA DASHBOARD")
    print("✅ Usando apenas endpoints validados pelos testes reais")
    print("🔓 Descoberta automática de POIs SEM FILTROS")
    print("=" * 80)
    
    token = get_openid_token()
    if not token:
        return False
    
    start_time = time.time()
    
    try:
        # 1. Descobrir todos os POIs usando endpoints validados
        pois_descobertos = descobrir_todos_pois_validados(token)
        print(f"\n🎯 TOTAL DE POIs DESCOBERTOS: {len(pois_descobertos)}")
        
        if pois_descobertos:
            print("📍 Primeiros 15 POIs encontrados:")
            for i, poi in enumerate(pois_descobertos[:15], 1):
                print(f"   {i:2d}. {poi}")
            if len(pois_descobertos) > 15:
                print(f"   ... e mais {len(pois_descobertos) - 15} POIs")
        
        # 2. Coletar eventos otimizado para dashboard
        events_data = coletar_dados_otimizado_dashboard(token)
        
        # 3. Coletar endpoints Basic essenciais
        basic_data = coletar_endpoints_basic_otimizado(token)
        
        # 4. Processar dados para dashboard
        processed_data = processar_dados_para_dashboard(events_data, basic_data, pois_descobertos)
        
        # 5. Criar estrutura final para dashboard
        dashboard_data = {
            'events': events_data,
            'vehicles': processed_data['vehicles'],
            'drivers': processed_data['drivers'],
            'pois_descobertos': pois_descobertos,
            'poi_statistics': processed_data['poi_stats'],
            'basic_endpoints': basic_data,
            'metadata': {
                'timestamp': datetime.now().isoformat(),
                'period_days': 30,
                'data_source': 'ENDPOINTS_VALIDADOS_PELOS_TESTES',
                'discovery_method': 'AUTOMATICA_SEM_FILTROS',
                'customer_id': VALID_CUSTOMER_CHILD_ID,
                'empresa': 'Suzano S.A.',
                'versao': 'DASHBOARD_OTIMIZADO_V2',
                'total_events': len(events_data),
                'total_vehicles': len(processed_data['vehicles']),
                'total_drivers': len(processed_data['drivers']),
                'total_pois_discovered': len(pois_descobertos),
                'collection_time_minutes': round((time.time() - start_time) / 60, 1)
            },
            'statistics': processed_data['general_stats']
        }
        
        # 6. Salvar dados
        filename = f'dashboard_suzano_otimizado_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(dashboard_data, f, ensure_ascii=False, indent=2, default=str)
        
        # 7. Gerar CSV dos eventos para análise
        csv_filename = f'eventos_suzano_dashboard_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
        df_eventos = pd.DataFrame(events_data)
        df_eventos.to_csv(csv_filename, index=False, encoding='utf-8-sig')
        
        # 8. Gerar relatório de extração
        relatorio = f"""# RELATÓRIO DE EXTRAÇÃO - DASHBOARD SUZANO OTIMIZADO

## INFORMAÇÕES GERAIS
- **Data/Hora:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}
- **Período coletado:** 30 dias (otimizado para dashboard)
- **Fonte:** Endpoints validados pelos testes reais
- **Tempo de coleta:** {dashboard_data['metadata']['collection_time_minutes']} minutos

## DADOS COLETADOS
- **Eventos:** {len(events_data):,}
- **POIs descobertos:** {len(pois_descobertos)}
- **Veículos únicos:** {len(processed_data['vehicles'])}
- **Motoristas únicos:** {len(processed_data['drivers'])}
- **Endpoints Basic:** {len(basic_data)}

## ESTATÍSTICAS OPERACIONAIS
- **Taxa de identificação:** {processed_data['general_stats']['identification_rate']}%
- **POI mais ativo:** {processed_data['general_stats']['most_active_poi']}
- **Média eventos/dia:** {processed_data['general_stats']['avg_events_per_day']}
- **Tipos de eventos únicos:** {processed_data['general_stats']['unique_event_types']}

## ENDPOINTS VALIDADOS UTILIZADOS
✅ /events/by-page (Specialized)
✅ /vehicles (Basic)
✅ /drivers (Basic)
✅ /fences/poi (Basic)
✅ /fences/embeddedfences (Basic)
✅ /fences/remotefences (Basic)
✅ /fences/logisticfences (Basic)
✅ /fences/speechfences (Basic)
✅ /tracking/latest (Basic)
✅ /pontos-notaveis/by-updated (Specialized)

## TOP 10 POIs MAIS ATIVOS
{chr(10).join(f"{i+1}. {poi}: {processed_data['poi_stats'].get(poi, {}).get('total_events', 0)} eventos" 
              for i, poi in enumerate(sorted(processed_data['poi_stats'].keys(), 
                                           key=lambda x: processed_data['poi_stats'][x]['total_events'], 
                                           reverse=True)[:10]))}

## ARQUIVOS GERADOS
1. {filename} - Dados completos em JSON
2. {csv_filename} - Eventos em CSV
3. RELATORIO_EXTRACAO_DASHBOARD.txt - Este relatório

## PRÓXIMOS PASSOS
1. Executar backend: python backend_suzano.py
2. Abrir dashboard: dashboard_suzano.html
3. Verificar POIs descobertos automaticamente
4. Monitorar alertas dinâmicos

---
SUZANO S.A. - Dashboard Otimizado com Endpoints Validados
Sistema sem filtros C09 - Descoberta automática de POIs
"""
        
        with open('RELATORIO_EXTRACAO_DASHBOARD.txt', 'w', encoding='utf-8') as f:
            f.write(relatorio)
        
        end_time = time.time()
        duration = end_time - start_time
        
        print(f"\n✅ EXTRAÇÃO OTIMIZADA CONCLUÍDA COM SUCESSO!")
        print(f"⏱️  Tempo total: {duration/60:.1f} minutos")
        print(f"📁 Arquivos gerados:")
        print(f"   • {filename} ({os.path.getsize(filename) / (1024*1024):.1f} MB)")
        print(f"   • {csv_filename} ({os.path.getsize(csv_filename) / (1024*1024):.1f} MB)")
        print(f"   • RELATORIO_EXTRACAO_DASHBOARD.txt")
        print(f"📊 Dados finais:")
        print(f"   • POIs descobertos: {len(pois_descobertos)}")
        print(f"   • Eventos (30 dias): {len(events_data):,}")
        print(f"   • Veículos únicos: {len(processed_data['vehicles'])}")
        print(f"   • Motoristas únicos: {len(processed_data['drivers'])}")
        print(f"   • Taxa identificação: {processed_data['general_stats']['identification_rate']}%")
        
        return True
        
    except Exception as e:
        print(f"\n❌ ERRO DURANTE A EXTRAÇÃO: {e}")
        return False

if __name__ == "__main__":
    print("🏢 SUZANO - Extração Otimizada para Dashboard")
    print("✅ Endpoints validados pelos testes reais")
    print("🔓 Descoberta automática de POIs sem filtros")
    print("⚡ Otimizado para performance do dashboard")
    print()
    
    sucesso = exportar_dados_dashboard_completo()
    if sucesso:
        print("\n🎉 Extração otimizada realizada com sucesso!")
        print("💡 Use os dados gerados com o backend e dashboard!")
        print("🚀 Próximo passo: python backend_suzano.py")
    else:
        print("\n❌ Erro na extração")
