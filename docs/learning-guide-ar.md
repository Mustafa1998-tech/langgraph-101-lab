# الدليل التعليمي بالعربية — LangGraph 101

هذا الدليل يشرح المشروع بالعربية: المفاهيم، وكل ملف مهم، وتكامل Ollama.
الوثائق الإنجليزية التفصيلية موجودة في `README.md` و`docs/*.md`.

---

## 1. ما هذا المشروع؟

مشروع تعليمي قابل للتشغيل يبني **رسمين بيانيين حقيقيين** باستخدام LangGraph:

| التطبيق | نوع المسار | ما يوضحه |
|---|---|---|
| المصادقة (Authentication) | خطي مع فروع شرطية | الحالة، العقد، الحواف، الحواف الشرطية، التجميع، الاستدعاء، الـ checkpointing |
| الأسئلة والأجوبة (Question answering) | متفرع + **دورة محدودة** | كل ما سبق + دورة بشرط توقف واضح + استدعاء نموذج LLM داخل عقدة + بديل حتمي |

> ⚠️ تطبيق المصادقة **تعليمي وليس جاهزاً للإنتاج**: لا يوجد حد لعدد المحاولات، ولا جلسات/JWT، ولا HTTPS، ولا سياسة كلمات مرور.

---

## 2. الطبقات الثلاث: كود LangGraph وكود LangChain وكودنا

قبل أي شيء، ميّز بين ثلاثة أنواع من الكود:

| الطبقة | أمثلة في المشروع | ما هي؟ |
|---|---|---|
| **كود مكتبة LangGraph** | `StateGraph`, `START`, `END`, `add_node`, `add_edge`, `add_conditional_edges`, `compile`, `invoke`, `InMemorySaver` | محرك التنسيق. لا نعدّله أبداً، بل نستدعيه. |
| **كود مكتبة LangChain** | `ChatOllama` من `langchain_ollama`، و`SystemMessage`/`HumanMessage` من `langchain_core.messages` | تكامل النماذج ورسائلها، ويُستخدم **داخل عقدة واحدة** فقط. |
| **كود تطبيقنا** | كل ما تحت `app/authentication/` و`app/question_answering/` | تصميم سير العمل: ما هي الحالة، ماذا تفعل كل خطوة، وأين يتفرع الرسم. |

LangGraph **لا يحتاج** LangChain: تطبيق المصادقة يستخدم LangGraph ومكتبة Python القياسية فقط.
LangChain يظهر في تطبيق الأسئلة فقط، داخل خدمة Ollama.

---

## 3. المفاهيم الأساسية

### 3.1 الحالة (State)

**التعريف:** الذاكرة المشتركة التي تمر عبر الرسم. تُعرَّف مرة واحدة (هنا `TypedDict`)، وكل عقدة تستقبلها وتعيد تحديثاً جزئياً يدمجه LangGraph.

**مثال من المشروع** (`app/authentication/state.py`):

```python
class AuthState(TypedDict, total=False):
    username: str
    password: str
    status: AuthStatus
    authenticated: bool
    message: str
```

`total=False` تعني أن العقدة قد تعيد مفتاحاً واحداً فقط:

```python
def validate_input(state: AuthState) -> dict:
    return {"username": username, "status": "pending"}
```

**لماذا يهم؟** لأن الحالة هي العقد الذي يربط الخطوات: لا متغيرات عامة ولا تمرير معاملات يدوياً بين الدوال.

**المكافئ في ASP.NET Core:** نموذج الطلب الذي يمر عبر سلسلة middleware أو action filters.

### 3.2 العقدة (Node)

**التعريف:** دالة عادية (متزامنة أو غير متزامنة) تُسجَّل بـ `add_node`. تستقبل الحالة وتعيد قاموس تحديثات.

**مثال:**

```python
def check_credentials(state: AuthState) -> dict:
    ...
    return {"status": "authenticated", "authenticated": True, "password": ""}
```

```python
builder.add_node("check_credentials", check_credentials)
```

**لماذا يهم؟** العقدة دالة عادية، لذلك تُختبر دون تشغيل الرسم إطلاقاً:

```python
update = check_credentials({"username": "alice", "password": "lab-pass-alice"})
assert update["authenticated"] is True
```

**المكافئ في ASP.NET Core:** action method أو مكوّن middleware.

### 3.3 الحافة (Edge)

**التعريف:** انتقال ثابت بين عقدتين. `START` و`END` عقدتان وهميتان للدخول والخروج.

```python
builder.add_edge(START, "validate_input")
builder.add_edge("success", END)
```

**المكافئ في ASP.NET Core:** الترتيب الثابت في pipeline.

### 3.4 الحافة الشرطية (Conditional Edge)

**التعريف:** دالة توجيه (router) تقرأ الحالة وتعيد اسم العقدة التالية أو `END`.

```python
def route_after_credentials(state: AuthState) -> Literal["success", "error"]:
    return "success" if state.get("authenticated") is True else "error"
```

```python
builder.add_conditional_edges(
    "check_credentials",
    route_after_credentials,
    {"success": "success", "error": "error"},
)
```

**لماذا يهم؟** هي مصدر كل التفرع: نجاح/خطأ، ترحيب/استرجاع، استمرار الحلقة/توقف.

**قاعدة ذهبية:** دالة التوجيه تقرر فقط؛ منطق العمل يبقى في العقد.

**المكافئ في ASP.NET Core:** توجيه الـ endpoint أو شرط داخل middleware يختار الفرع التالي.

### 3.5 الرسم البياني للحالة (StateGraph)

**التعريف:** الـ builder الذي يصف سير العمل. لا ينفّذ شيئاً بحد ذاته.

```python
from langgraph.graph import StateGraph

builder = StateGraph(AuthState)
builder.add_node(...)
builder.add_edge(...)
builder.add_conditional_edges(...)
```

### 3.6 التجميع (Compilation)

**التعريف:** `compile()` يتحقق من البنية (كل حافة تشير إلى عقدة موجودة، نقطة دخول واضحة...) ويعيد كائناً قابلاً للتنفيذ.

```python
authentication_graph = builder.compile()
```

**لماذا يهم؟** الأخطاء البنيوية تظهر مبكراً. بعد التجميع لا يتأثر الكائن المُجمَّع بأي تعديل لاحق على الـ builder.

**المكافئ في ASP.NET Core:** `app.Build()` بعد تركيب الـ pipeline.

### 3.7 الاستدعاء (Invocation)

**التعريف:** تنفيذ الرسم مرة واحدة بحالة أولية:

```python
final_state = authentication_graph.invoke(
    {"username": "alice", "password": "lab-pass-alice", "status": "pending"}
)
```

القيمة المعادة هي **الحالة النهائية**. ولعرض التحديثات خطوة بخطوة نستخدم `stream(..., stream_mode="updates")`.

**المكافئ في ASP.NET Core:** إرسال طلب عبر الـ pipeline واستلام الاستجابة.

### 3.8 المسار الخطي (Linear workflow)

سلسلة حواف غير مشروطة:

```text
START → validate_input → success → END
```

المسار السعيد في تطبيق المصادقة خطي تقريباً، والتفرع يحدث فقط عند إدخال ناقص أو بيانات خاطئة.

### 3.9 المسار الدوري (Cyclic workflow)

عقدة تعيد التوجيه إلى عقدة سابقة. **كل دورة تحتاج شرط توقف**، وإلا أوقفها LangGraph عند `recursion_limit` (الافتراضي 25) بخطأ.

في تطبيق الأسئلة:

```python
builder.add_edge("refine_query", "retrieve_context")   # الدورة
```

وشرط التوقف داخل `route_after_assessment`:

```python
if int(state.get("attempts", 0)) >= MAX_RETRIEVAL_ATTEMPTS:   # ميزانية المحاولات
    return "done"
if float(state.get("coverage", 0.0)) >= COVERAGE_THRESHOLD:   # جودة كافية
    return "done"
```

تتبّع حقيقي لسؤال ضعيف التغطية:

```text
retrieve_context (محاولة 1) → assess_answer (تغطية 0.333)
→ refine_query (يضيف: memory, checkpoint) → retrieve_context (محاولة 2)
→ assess_answer → END
```

### 3.10 الـ Checkpointing والاستمرارية

**التعريف:** حفظ الحالة بعد كل خطوة تحت مفتاح `thread_id`.

```python
from langgraph.checkpoint.memory import InMemorySaver

graph = build_authentication_graph(checkpointer=InMemorySaver())
config = {"configurable": {"thread_id": "thread-1"}}
graph.invoke({"username": "alice", "password": "lab-pass-alice"}, config)

graph.get_state(config)                 # الحالة الحالية المحفوظة
list(graph.get_state_history(config))   # كل الخطوات المحفوظة
```

`InMemorySaver` يحفظ في ذاكرة العملية؛ توجد حفظات SQLite وPostgres للاستمرار بعد إعادة التشغيل.

**لماذا يهم؟** يتيح استئناف التنفيذ، فحص الحالات السابقة، والتدخل البشري (human-in-the-loop).

**المكافئ في ASP.NET Core:** جلسة أو distributed cache بمفتاح جلسة، لكن مع تاريخ كامل لكل خطوة.

### 3.11 معالجة الأخطاء (Error handling)

على مستويين:

**1) داخل العقدة** — تحويل الفشل المتوقع إلى تحديث حالة:

```python
try:
    answer = llm_service.generate_answer(...)
    return {"used_llm": True, "answer": answer}
except llm_service.LLMServiceError as exc:
    return {"used_llm": False, "answer": fallback, "llm_error": str(exc)}
```

ثم توجّه الحالة إلى عقدة خطأ أو بديل عبر الحافة الشرطية.

**2) شبكات أمان LangGraph** — `recursion_limit` للدورات المفرطة، و`RetryPolicy` للعقد التي تستدعي خدمات غير مستقرة.

**المكافئ في ASP.NET Core:** `try/catch` + middleware لمعالجة الأخطاء + سياسات إعادة المحاولة (Polly).

---

## 4. شرح الملفات المهمة

> ملاحظة: بنية المجلدات هذه **تنظيمية خاصة بهذا المشروع**، وليست مفروضة من LangGraph.
> LangGraph مكتبة: يمكنك وضع كل الرسم في ملف واحد ولن تتأثر.

### 4.1 `app/authentication/state.py`

1. **المسؤولية:** تعريف شكل الحالة المشتركة `AuthState`.
2. **لماذا موجود؟** فصل "شكل البيانات" عن "منطق الخطوات"، فيستطيع أي ملف آخر استيراد النوع دون استيراد العقد.
3. **مفاهيم LangGraph:** State (الحالة).
4. **يعتمد على:** لا شيء (Python القياسية فقط).
5. **عند التنفيذ:** لا يحدث شيء فعلياً عند الاستيراد؛ مجرد تعريف نوع.
6. **مكافئ ASP.NET Core:** ViewModel/DTO.

### 4.2 `app/authentication/nodes.py`

1. **المسؤولية:** أربع عقد: `validate_input`, `check_credentials`, `success_node`, `error_node`، ومخزن المستخدمين التجريبي (تجزئات فقط).
2. **لماذا موجود؟** كل عقدة خطوة واحدة صغيرة قابلة للاختبار منفصلة.
3. **مفاهيم LangGraph:** Node؛ كل دالة تعيد تحديثاً جزئياً للحالة.
4. **يعتمد على:** `app.authentication.state`.
5. **عند التنفيذ:** تُستدعى الدالة من الرسم؛ تقرأ الحالة، تتحقق، وتعيد قاموس تحديثات (لا تعدّل الحالة مباشرة).
6. **مكافئ ASP.NET Core:** دوال الخدمة/الـ actions التي تتخذ قرارات المصادقة.

**نقاط أمنية في هذا الملف:**
- كلمات المرور مخزنة كتجزئات PBKDF2-HMAC-SHA256 مع salt عشوائي لكل مستخدم.
- المقارنة بـ `hmac.compare_digest` (ثابتة الزمن).
- المستخدم غير الموجود يدفع تكلفة تجزئة وهمية لتقليل كشف الأسماء عبر الزمن.
- كلمة المرور تُمسح من الحالة فور التحقق، ولا تُسجَّل في السجلات أبداً.

### 4.3 `app/authentication/routing.py`

1. **المسؤولية:** دالتا التوجيه `route_after_validation` و`route_after_credentials`.
2. **لماذا موجود؟** فصل قرار "إلى أين" عن "ماذا نفعل" كما يوصي تصميم LangGraph.
3. **مفاهيم LangGraph:** Conditional Edge.
4. **يعتمد على:** `app.authentication.state` (للنوع فقط).
5. **عند التنفيذ:** يستدعيها محرك LangGraph بعد العقدة المعنية، وتعيد اسم العقدة التالية كنص.
6. **مكافئ ASP.NET Core:** شرط اختيار الـ endpoint/الفرع التالي.

### 4.4 `app/authentication/workflow.py`

1. **المسؤولية:** بناء الرسم وتجميعه، ثم `authenticate()` الذي يستدعيه ويحوّل الحالة النهائية إلى `LoginResponse`.
2. **لماذا موجود؟** المكان الوحيد الذي يربط القطع معاً.
3. **مفاهيم LangGraph:** `StateGraph`, `START`, `END`, `add_node`, `add_edge`, `add_conditional_edges`, `compile`, `invoke`.
4. **يعتمد على:** `nodes.py`, `routing.py`, `state.py`, `shared.schemas`.
5. **عند التنفيذ:** يُجمَّع الرسم مرة عند الاستيراد (`authentication_graph = build_authentication_graph()`)، ثم كل استدعاء لـ `authenticate()` يشغّل `invoke()` بحالة أولية جديدة.
6. **مكافئ ASP.NET Core:** إعداد الـ pipeline في `Program.cs` + نقطة استدعاء واحدة.

### 4.5 `app/question_answering/state.py`

1. **المسؤولية:** `QaState` + `RetrievedChunk`.
2. **لماذا موجود؟** كل قيم الحالة قابلة للتسلسل JSON، لذا يمكن حفظها بـ checkpointer لاحقاً دون تغيير.
3. **مفاهيم LangGraph:** State.
4. **يعتمد على:** لا شيء.
5. **عند التنفيذ:** تعريف أنواع فقط.
6. **مكافئ ASP.NET Core:** DTO.

### 4.6 `app/question_answering/knowledge_base.py`

1. **المسؤولية:** قاعدة معرفة محلية عن LangGraph + دالة استرجاع حتمية بسيطة (تطابق كلمات مع أوزان: العنوان 3، الوسوم 2، المحتوى 1).
2. **لماذا موجود؟** يوضح كيف تقرأ عقدة من الحالة وتستعلم مورداً محلياً وتكتب النتيجة في الحالة، دون أي خدمة خارجية أو تكاملات embeddings.
3. **مفاهيم LangGraph:** لا شيء مباشرة؛ هو مورد تستخدمه عقدة الاسترجاع.
4. **يعتمد على:** `app.question_answering.state` (اسم فقط).
5. **عند التنفيذ:** عند الاستيراد يُبنى ثابت `KNOWLEDGE_BASE`؛ عند الاستدعاء تُقيَّم الوثائق وتُرتَّب وتُعاد أفضل ثلاث.
6. **مكافئ ASP.NET Core:** repository/خدمة بيانات محلية.

### 4.7 `app/question_answering/llm_service.py`

1. **المسؤولية:** التكامل الوحيد مع Ollama: قراءة الإعدادات من البيئة، فحص الاتصال، توليد الإجابة عبر `ChatOllama`، وتحويل الأخطاء إلى استثناءات مصنَّفة.
2. **لماذا موجود؟** العزل: بقية التطبيق لا تستورد `langchain_ollama` إطلاقاً؛ تغيير المزوّد يعني تعديل هذا الملف فقط.
3. **مفاهيم LangGraph:** لا شيء؛ الخدمة لا تعرف أن رسماً بيانياً موجود.
4. **يعتمد على:** `httpx` (فحص `/api/tags`)، `langchain_ollama.ChatOllama`، `langchain_core.messages`، `app.shared.schemas`.
5. **عند التنفيذ:** `load_settings()` يقرأ متغيرات البيئة؛ `generate_answer()` يفحص الاتصال ثم يستدعي النموذج ويعيد النص أو يرفع خطأً مصنَّفاً.
6. **مكافئ ASP.NET Core:** خدمة `HttpClient` مسجلة مع Typed Client ومعالجة أخطاء/fallback.

### 4.8 `app/question_answering/nodes.py`

1. **المسؤولية:** تسع عقد: تحقق، تصنيف نية، ترحيب، استرجاع، غير مدعوم، توليد إجابة (LLM أو بديل حتمي)، تقييم التغطية، وتحسين الاستعلام.
2. **لماذا موجود؟** قلب الـ workflow: يوضح مشاركة الحالة بين الخطوات وتغيّر المسار حسب المحتوى.
3. **مفاهيم LangGraph:** Node، State، Error handling، ودورة تُدار عبر الحواف.
4. **يعتمد على:** `state.py`, `knowledge_base.py`, `llm_service.py`.
5. **عند التنفيذ:** كل عقدة تستقبل الحالة وتعيد تحديثاً؛ `generate_answer` هي العقدة الوحيدة التي تتصل بالنموذج المحلي، وتلتقط أخطاءه لتعود بإجابة حتمية.
6. **مكافئ ASP.NET Core:** خطوات المعالجة داخل action/service.

### 4.9 `app/question_answering/routing.py`

1. **المسؤولية:** أربع دوال توجيه: بعد التحقق، بعد تصنيف النية، بعد الاسترجاع، وبعد تقييم الإجابة.
2. **لماذا موجود؟** الأخيرة تحديداً هي **شرط إنهاء الدورة**.
3. **مفاهيم LangGraph:** Conditional Edge.
4. **يعتمد على:** `nodes.py` (الثوابت) و`state.py`.
5. **عند التنفيذ:** تُستدعى بعد العقدة وتعيد اسم العقدة التالية.
6. **مكافئ ASP.NET Core:** منطق اختيار الفرع التالي.

### 4.10 `app/question_answering/workflow.py`

1. **المسؤولية:** بناء الرسم (9 عقد، 4 حواف شرطية، دورة واحدة) وتجميعه، ثم `answer_question()` لتحويل الحالة النهائية إلى `AnswerResponse`.
2. **لماذا موجود؟** نقطة الربط بين التصميم والتنفيذ.
3. **مفاهيم LangGraph:** كل واجهات الرسم الأساسية.
4. **يعتمد على:** `nodes.py`, `routing.py`, `state.py`, `shared.schemas`.
5. **عند التنفيذ:** يُجمَّع مرة عند الاستيراد، وكل سؤال يشغّل `invoke()` مستقلاً.
6. **مكافئ ASP.NET Core:** إعداد pipeline + نقطة استدعاء.

### 4.11 `app/shared/schemas.py`

1. **المسؤولية:** نماذج Pydantic للحدود العامة: `LoginRequest/Response`, `QuestionRequest`, `AnswerResponse`, `OllamaStatus`, `HealthResponse`.
2. **لماذا موجود؟** فصل عقد الـ API عن حالة الرسم الداخلية: كلمة المرور موجودة في الحالة (لازمة للتحقق) لكنها **غير موجودة في أي نموذج استجابة**.
3. **مفاهيم LangGraph:** لا شيء.
4. **يعتمد على:** `pydantic`.
5. **عند التنفيذ:** تحقق من صحة البيانات الداخلة والخارجة تلقائياً.
6. **مكافئ ASP.NET Core:** DTOs مع DataAnnotations.

### 4.12 `app/shared/logging_config.py`

1. **المسؤولية:** تنسيق السجلات + فلتر إخفاء الأسرار + تحويل مخرجات الطرفية إلى UTF-8.
2. **لماذا موجود؟** على Windows الطرفية الافتراضية cp1252 ولا تستطيع طباعة العربية؛ كما أن الفلتر خط دفاع إضافياً ضد تسريب `password=...` إلى السجلات.
3. **مفاهيم LangGraph:** لا شيء.
4. **يعتمد على:** `logging`, `sys`, `re`.
5. **عند التنفيذ:** يضبط معالجاً واحداً على الجذر ويستبدل أي نمط يشبه السر بـ `<redacted>`.
6. **مكافئ ASP.NET Core:** `ILogger` + log scrubber.

### 4.13 `app/api/routes.py`

1. **المسؤولية:** ثلاثة endpoints: `GET /api/health`, `POST /api/auth/login`, `POST /api/questions/ask`.
2. **لماذا موجود؟** واجهة HTTP اختيارية فوق الرسوم.
3. **مفاهيم LangGraph:** لا شيء؛ يستدعي `authenticate()` و`answer_question()` اللتان تستدعيان الرسوم المُجمَّعة.
4. **يعتمد على:** `authentication.workflow`, `question_answering.workflow`, `llm_service`, `shared.schemas`.
5. **عند التنفيذ:** FastAPI يتحقق من الحمولة ثم ينادي الطبقة اللازمة ويعيد نموذج الاستجابة.
6. **مكافئ ASP.NET Core:** Controller/Minimal API.

### 4.14 `app/main.py`

1. **المسؤولية:** إنشاء تطبيق FastAPI، تحميل `.env` (اختياري)، إعداد السجلات، وتشغيله.
2. **لماذا موجود؟** نقطة الدخول.
3. **مفاهيم LangGraph:** لا شيء.
4. **يعتمد على:** `api.routes`, `shared.logging_config`, `dotenv`.
5. **عند التنفيذ:** يُنشأ `app` ويُركَّب الـ router؛ عند `python -m app.main` يبدأ uvicorn على 127.0.0.1:8000.
6. **مكافئ ASP.NET Core:** `Program.cs`.

### 4.15 `tests/`

| الملف | يغطي |
|---|---|
| `test_authentication.py` | كل عقدة، التوجيه، نجاح/كلمة خاطئة/مستخدم مجهول/إدخال ناقص، عدم تسريب كلمة المرور |
| `test_question_answering.py` | التحقق، النية، الاسترجاع، أوضاع LLM والبديل عند الفشل، شرط إنهاء الدورة |
| `test_workflows.py` | بنية الرسوم، ترتيب العقد المنفَّذة، الـ checkpointing، فلتر السجلات، وكل نقاط الـ API |

**النتيجة الفعلية:** `54 passed` (تم تشغيلها فعلياً، وليست ادعاءً).

---

## 5. تكامل Ollama بالكامل

### 5.1 الإعدادات (من متغيرات البيئة)

| المتغير | الافتراضي | المعنى |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | عنوان خدمة Ollama المحلية |
| `OLLAMA_MODEL` | فارغ | اسم نموذج **مثبَّت مسبقاً** (مثل `qwen2.5:1.5b`) |
| `OLLAMA_TIMEOUT_SECONDS` | `60` | مهلة التوليد |
| `QA_MODE` | `auto` | `auto` أو `llm` أو `deterministic` |

انسخ `.env.example` إلى `.env` واضبط القيم. عند غياب `.env` تعمل القيم الافتراضية، ويكون الوضع حتمياً إن كان `OLLAMA_MODEL` فارغاً.

### 5.2 الأوضاع

| الوضع | السلوك |
|---|---|
| `auto` (افتراضي) | جرّب Ollama إذا كان `OLLAMA_MODEL` مضبوطاً، وعُد إلى الإجابة الحتمية عند أي فشل |
| `llm` | جرّب Ollama دائماً، مع البديل الحتمي عند الفشل |
| `deterministic` | لا تستدع النموذج أبداً (للاختبارات والعروض دون إنترنت) |

### 5.3 كيف تستدعي عقدة LangGraph النموذج المحلي؟

```text
generate_answer (عقدة، كودنا)
  └─ llm_service.load_settings()               # قراءة متغيرات البيئة
  └─ llm_service.generate_answer()             # خدمة معزولة
       ├─ GET {OLLAMA_BASE_URL}/api/tags       # فحص الاتصال ووجود النموذج
       ├─ ChatOllama(model=...).invoke(messages)   # تكامل LangChain → HTTP إلى Ollama
       └─ يعيد النص أو يرفع خطأً مصنَّفاً
  └─ يعيد {"answer": ..., "used_llm": True/False, "llm_error": ...}
```

نقاط مهمة:

- **LangGraph مسؤول عن التنسيق** (الحالة، الانتقالات، التوجيه)؛ Ollama مجرد مزوّد نموذج لا يعرف شيئاً عن الرسم.
- استدعاء النموذج **داخل العقدة** كما يشترط التصميم، وليس قبل الرسم أو بعده.
- المصادقة لا تستخدم النموذج إطلاقاً — حتمية ومستقلة.

### 5.4 معالجة الأخطاء

| الفشل | الاستثناء | النتيجة |
|---|---|---|
| Ollama غير مشغّل | `OllamaUnavailableError` | إجابة حتمية + `llm_error` في الاستجابة |
| النموذج غير مثبَّت | `OllamaModelMissingError` | إجابة حتمية + رسالة بأسماء النماذج المتاحة |
| مهلة | `OllamaGenerationError` | إجابة حتمية + سبب |
| خطأ توليد آخر | `OllamaGenerationError` | إجابة حتمية + سبب |

الرسم يصل دائماً إلى `status='answered'`: النموذج تحسين اختياري، وليس نقطة فشل واحدة.

### 5.5 التحقق يدوياً على Windows

```powershell
# قائمة النماذج المثبتة (لا تنزّل شيئاً)
& "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" list

# فحص الاتصال
Invoke-RestMethod http://localhost:11434/api/tags
```

ثم:

```powershell
$env:QA_MODE = "auto"
$env:OLLAMA_MODEL = "qwen2.5:1.5b"
.venv\Scripts\python.exe -m uvicorn app.main:app
```

### 5.6 متى تكون الإجابة الحتمية؟

عند `QA_MODE=deterministic`، أو غياب `OLLAMA_MODEL`، أو فشل الاتصال/النموذج/التوليد. الإجابة تُركَّب من الوثائق المسترجعة (أفضل وثيقتين: العنوان + المحتوى).

---

## 6. الأمان

- كلمات المرور التجريبية موجودة كنصوص فقط في الوثائق، وليست في الكود.
- تجزئات PBKDF2-HMAC-SHA256 بـ 240,000 تكرار وsalt عشوائي لكل مستخدم.
- مقارنة ثابتة الزمن `hmac.compare_digest`.
- كلمة المرور تُمسح من الحالة بعد التحقق، ولا تظهر في الاستجابات.
- فلتر السجلات يخفي أنماط `password=...`/`token: ...`.
- المستخدم المجهول وكلمة المرور الخاطئة يعطيان نفس الرسالة العلنية.

**ما ينقص للإنتاج:** تحديد معدل المحاولات، قفل الحساب، MFA، إصدار جلسات/JWT، HTTPS، سياسة كلمات مرور، سجل تدقيق.

---

## 7. التشغيل على Windows

```powershell
cd "C:\Users\a\Desktop\Build LangGraph 101 – Stateful AI Workflows Lab\langgraph-101-lab"

# بيئة افتراضية (تحقق فعلياً بمفسّر Python 3.11.9 المثبَّت على هذا الجهاز)
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# الاختبارات
.venv\Scripts\python.exe -m pytest -v

# الواجهة
.venv\Scripts\python.exe -m uvicorn app.main:app --reload
# ثم افتح http://127.0.0.1:8000/docs

# الواجهة الأمامية (في طرفية ثانية)
cd frontend
npm install
npm run dev
# ثم افتح http://localhost:5173
```

> ملاحظة: إن لم يكن `python`/`py` على PATH بعد التثبيت الحديث، استخدم المسار الكامل أعلاه أو أعد فتح الطرفية.

المنافذ: FastAPI على `8000`، Vite على `5173`، وOllama على `11434`.

---

## 8. الواجهة الأمامية (React + IBM Carbon)

```
frontend/
├── src/api/          # طبقة الخدمات: client.ts (axios) وworkflows.ts (JSON + SSE) وtypes.ts
├── src/i18n/         # القواميس العربية/الإنجليزية وLanguageContext (RTL/LTR)
├── src/components/   # AppHeader، Feedback، WorkflowGraph (React Flow)، WorkflowNode
├── src/pages/        # Dashboard، Authentication، QuestionAnswering، Visualizer، Executions، Learning
└── src/test/         # اختبارات Vitest + Testing Library
```

**الشاشات الست:**
1. **لوحة التحكم** — حالة الخادم وOllama واسم النموذج وعدد سير العمل وآخر تنفيذ.
2. **مختبر المصادقة** — نموذج دخول يعرض النتيجة والعقد المنفَّذة والحالة قبل/بعد (دون كلمة المرور إطلاقاً).
3. **مختبر الأسئلة والأجوبة** — محادثة مع Qwen المحلي، مع وضع الإجابة والمصادر وخطوات المعالجة.
4. **مخطط سير العمل** — رسم React Flow الحقيقي من الخادم، وتتغير ألوان العقد أثناء التنفيذ حسب أحداث SSE الفعلية (pending/active/completed/error)، وتُبرَز الحواف المنفَّذة.
5. **مراقب التنفيذ** — كل التنفيذات المحفوظة في ذاكرة الخادم مع نتيجة كل عقدة والحالة النهائية.
6. **التعلّم** — المفاهيم بالعربية والإنجليزية مع مقابل ASP.NET Core.

**ملاحظات مهمة:**
- الواجهة لا تتصل بـ Ollama مباشرة أبداً؛ كل شيء عبر FastAPI.
- لا يوجد أي منطق LangGraph داخل React.
- العربية RTL افتراضياً والإنجليزية LTR عند الطلب، مع ثيم فاتح/داكن من Carbon.
- دعم Carbon للـ RTL محدود رسمياً؛ التنفيذ هنا best-effort موثَّق.

---

## 9. تمارين مقترحة

1. أضف وثيقة معرفة جديدة إلى `KNOWLEDGE_BASE` واكتب اختباراً يسترجعها.
2. أضف عقدة `lockout` لتطبيق المصادقة تمنع أكثر من ثلاث محاولات (عدّاد في الحالة).
3. غيّر `MAX_RETRIEVAL_ATTEMPTS` إلى 3 وراقب أثر ذلك على تتبّع التنفيذ.
4. أضف checkpointer لتطبيق الأسئلة ثم استخدم `get_state_history` لعرض الخطوات.
5. استبدل `ChatOllama` بمزوّد آخر داخل `llm_service.py` فقط، وتأكد أن بقية المشروع لم يتغير.
6. أضف شاشة جديدة في `frontend/src/pages/` وسجّلها في `App.tsx`، ثم راقب تدفق البيانات عبر `api/workflows.ts`.
