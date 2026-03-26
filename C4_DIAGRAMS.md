# Prod Copilot — C4 Diagrams

## Level 1: System Context

Кто использует систему и с чем она взаимодействует.

```mermaid
C4Context
    title System Context — Prod Copilot

    Person(user, "Пользователь", "Маркетолог / аналитик / разработчик")
    Person(admin, "Администратор", "Управляет пользователями и подтверждениями")

    System(copilot, "Prod Copilot", "AI-копилот для оркестрации API: загружает Swagger-спецификации, выполняет запросы на естественном языке через LLM-оркестратор")

    System_Ext(external_apis, "Внешние API", "Любые REST API, описанные Swagger/OpenAPI спецификациями (Marketing API, CRM, и др.)")
    System_Ext(llm_provider, "LLM Provider", "OpenAI-совместимый API (vLLM / Qwen3-32B-AWQ / OpenAI)")

    Rel(user, copilot, "Задаёт запросы на естественном языке, загружает Swagger-спецификации", "WebSocket / HTTPS")
    Rel(admin, copilot, "Подтверждает/отклоняет мутирующие операции, управляет доступом", "HTTPS")
    Rel(copilot, external_apis, "Выполняет API-вызовы по плану LLM", "HTTP/HTTPS")
    Rel(copilot, llm_provider, "Классификация intent, планирование, генерация параметров", "OpenAI API")
```

---

## Level 2: Container

Контейнеры (приложения и хранилища), из которых состоит система.

```mermaid
C4Container
    title Container Diagram — Prod Copilot

    Person(user, "Пользователь")

    System_Boundary(copilot, "Prod Copilot") {
        Container(frontend, "Frontend", "Vue 3 / TypeScript / PrimeVue / VueFlow", "SPA: чат, управление Swagger, карта API, дашборд, сценарии")
        Container(backend, "Backend", "Python / FastAPI", "REST API + WebSocket: авторизация (JWT), загрузка Swagger, оркестрация запросов, CRUD сценариев/виджетов")
        Container(mlops, "MLOps", "Python / FastAPI", "LLM-оркестратор: классификация intent, планирование, пошаговое выполнение, RAG-поиск, sandbox")
        ContainerDb(postgres, "PostgreSQL", "pgvector/pgvector:pg16", "Swagger-источники, эндпоинты, эмбеддинги (vector 384), пользователи, сценарии, виджеты, связи")
        Container(vllm, "vLLM", "vLLM / Qwen3-32B-AWQ", "Inference-сервер: OpenAI-совместимый API, GPU (NVIDIA)")
    }

    System_Ext(external_apis, "Внешние API", "Marketing API, CRM, любые REST API")

    Rel(user, frontend, "Использует", "HTTPS :8080")
    Rel(frontend, backend, "Запросы и стриминг", "WebSocket JSON :8000")
    Rel(backend, mlops, "Оркестрация", "HTTP SSE :8001")
    Rel(backend, postgres, "Чтение/запись", "asyncpg :5432")
    Rel(mlops, vllm, "LLM-вызовы", "OpenAI API :11434")
    Rel(mlops, postgres, "RAG: индексация и поиск эмбеддингов", "asyncpg :5432")
    Rel(mlops, external_apis, "Выполнение API-вызовов по плану", "httpx HTTP/HTTPS")
```

---

## Level 3: Component — Backend

Компоненты внутри Backend-контейнера.

```mermaid
flowchart TB
    frontend["Frontend"]
    mlops_ext["MLOps :8001"]
    db[("PostgreSQL + pgvector")]

    subgraph backend["Backend — FastAPI :8000"]
        direction TB

        subgraph routers["API Routers"]
            auth_api["Auth API<br/><i>JWT, регистрация, логин</i>"]
            swagger_api["Swagger API<br/><i>загрузка и парсинг спецификаций</i>"]
            endpoints_api["Endpoints API<br/><i>список, фильтрация, поиск</i>"]
            query_ws["Query WebSocket<br/><i>стриминг шагов и результатов</i>"]
            relations_api["Relations API<br/><i>карта связей, suggestions</i>"]
            scenarios_api["Scenarios API<br/><i>CRUD сценариев</i>"]
            widgets_api["Widgets API<br/><i>виджеты дашборда</i>"]
            confirmations_api["Confirmations API<br/><i>подтверждение мутаций</i>"]
            history_api["History API<br/><i>история чатов</i>"]
        end

        subgraph services["Services"]
            swagger_parser["Swagger Parser<br/><i>OpenAPI 3.x / Swagger 2.0</i>"]
            mlops_client["MLOps Client<br/><i>httpx AsyncClient, SSE</i>"]
            rag_service["RAG Service<br/><i>индексация + поиск</i>"]
            auth_mw["Auth Middleware<br/><i>JWT + X-User-Role</i>"]
        end
    end

    frontend -->|"WebSocket JSON"| query_ws
    frontend -->|"REST"| auth_api & swagger_api & endpoints_api
    frontend -->|"REST"| relations_api & scenarios_api & widgets_api
    frontend -->|"REST"| confirmations_api & history_api

    swagger_api --> swagger_parser
    swagger_api --> rag_service
    endpoints_api --> rag_service
    query_ws --> mlops_client
    mlops_client -->|"HTTP SSE"| mlops_ext

    auth_api -->|"users"| db
    swagger_api -->|"swagger_sources"| db
    relations_api -->|"entity_relations"| db
    scenarios_api -->|"scenario_runs"| db
    widgets_api -->|"widget_configs"| db
    confirmations_api -->|"confirmations"| db

    style backend fill:#e8f5e9,stroke:#2e7d32
    style routers fill:#e3f2fd,stroke:#1565c0
    style services fill:#fff3e0,stroke:#e65100
```

---

## Level 3: Component — MLOps

Компоненты внутри MLOps-контейнера.

```mermaid
flowchart TB
    backend_ext["Backend :8000"]
    vllm["vLLM — Qwen3-32B :11434"]
    db[("PostgreSQL + pgvector")]
    apis["Внешние API"]

    subgraph mlops["MLOps — FastAPI :8001"]
        direction TB

        orchestrate_api["Orchestrate API<br/><i>SSE-стриминг оркестрации</i>"]

        subgraph orchestrator["Orchestrator"]
            planner["Planner<br/><i>intent + план шагов</i>"]
            executor["Executor<br/><i>пошаговое выполнение</i>"]
            agent_loop["Agent Loop<br/><i>ReAct tool-calling</i>"]
        end

        subgraph llm["LLM Clients"]
            llm_client["LLM Client<br/><i>openai.AsyncOpenAI</i>"]
            mock_client["Mock Client<br/><i>тесты без LLM</i>"]
        end

        subgraph rag["RAG"]
            rag_embed["Embeddings<br/><i>sentence-transformers 384d</i>"]
            rag_search["Search<br/><i>cosine similarity</i>"]
        end

        subgraph tools["MCP Tools"]
            api_exec["API Executor<br/><i>httpx HTTP-вызовы</i>"]
            data_proc["Data Processor<br/><i>pandas pipeline</i>"]
            sandbox["Code Sandbox<br/><i>subprocess Python</i>"]
        end
    end

    backend_ext -->|"HTTP SSE"| orchestrate_api
    orchestrate_api --> planner & agent_loop
    planner --> executor
    planner & executor & agent_loop --> llm_client
    llm_client -->|"OpenAI API"| vllm

    executor --> api_exec & data_proc & sandbox
    api_exec -->|"httpx"| apis

    rag_embed & rag_search -->|"vector(384)"| db

    style mlops fill:#fce4ec,stroke:#c62828
    style orchestrator fill:#f3e5f5,stroke:#6a1b9a
    style llm fill:#e8eaf6,stroke:#283593
    style rag fill:#e0f7fa,stroke:#00695c
    style tools fill:#fff3e0,stroke:#e65100
```

---

## Level 3: Component — Frontend

Компоненты внутри Frontend-контейнера.

```mermaid
flowchart TB
    user(["Пользователь"])
    backend_ext["Backend :8000"]

    subgraph frontend["Frontend — Vue 3 :8080"]
        direction TB

        subgraph views["Views"]
            chat["ChatView<br/><i>чат + стриминг</i>"]
            swagger["SwaggerView<br/><i>загрузка спецификаций</i>"]
            maps["ApiMapsView<br/><i>VueFlow граф связей</i>"]
            scenarios["ScenariosView<br/><i>VueFlow граф сценариев</i>"]
            dashboard["DashboardView<br/><i>ECharts виджеты</i>"]
            login["LoginView<br/><i>авторизация</i>"]
        end

        subgraph stores["Pinia Stores"]
            auth_store["Auth Store<br/><i>JWT, роль</i>"]
            chat_store["Chat Store<br/><i>сообщения, WS</i>"]
            swagger_store["Swagger Store<br/><i>источники</i>"]
        end

        subgraph clients["Transport"]
            ws["WebSocket Client"]
            http["HTTP Client — Axios"]
        end
    end

    user --> chat & swagger & maps & dashboard & login

    chat --> chat_store --> ws
    login --> auth_store --> http
    swagger --> swagger_store --> http
    maps & scenarios & dashboard --> http

    ws -->|"WebSocket"| backend_ext
    http -->|"REST + JWT"| backend_ext

    style frontend fill:#e8f5e9,stroke:#2e7d32
    style views fill:#e3f2fd,stroke:#1565c0
    style stores fill:#fff3e0,stroke:#e65100
    style clients fill:#f3e5f5,stroke:#6a1b9a
```

---

## Обзор уровней

| Уровень | Что показывает | Аудитория |
|---------|---------------|-----------|
| **L1 Context** | Система, пользователи, внешние зависимости | Все стейкхолдеры |
| **L2 Container** | 5 контейнеров + их протоколы | Архитекторы, DevOps |
| **L3 Backend** | 12 компонентов: API-роутеры + сервисы | Backend-разработчики |
| **L3 MLOps** | 11 компонентов: оркестратор + MCP-инструменты + RAG | ML-инженеры |
| **L3 Frontend** | 10 компонентов: views + stores + клиенты | Frontend-разработчики |
