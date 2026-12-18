/** F. Learning: LangGraph concepts in Arabic and English + ASP.NET Core analogies. */

import { Accordion, AccordionItem, Tag } from '@carbon/react'
import { PageHeading } from '../components/Feedback'
import { useLanguage } from '../i18n/LanguageContext'

interface Concept {
  id: string
  titleAr: string
  titleEn: string
  ar: string
  en: string
  dotnet: string
}

const CONCEPTS: Concept[] = [
  {
    id: 'langgraph',
    titleAr: 'ما هو LangGraph؟',
    titleEn: 'What is LangGraph?',
    ar: 'مكتبة Python منخفضة المستوى لبناء سير عمل ووكيلات تحتفظ بالحالة. تُعرّف رسماً بيانياً من عقد وحواف، ثم تجمّعه وتستدعيه. لا تفرض أي بنية مجلدات — التنظيم في هذا المشروع اختيار هندسي.',
    en: 'A low-level orchestration library for stateful workflows and agents. You define a graph of nodes and edges, compile it and invoke it. It imposes no folder structure.',
    dotnet: 'ASP.NET Core: أقرب شبيه هو pipeline مكوّن من middleware وendpoint routing، مع حالة تنتقل بين المراحل.',
  },
  {
    id: 'state',
    titleAr: 'الحالة (State)',
    titleEn: 'State',
    ar: 'الذاكرة المشتركة التي تمر عبر الرسم. تُعرَّف مرة واحدة (هنا TypedDict)، وكل عقدة تستقبلها وتعيد تحديثاً جزئياً يدمجه LangGraph في الحالة.',
    en: 'The shared memory of the graph. Defined once as a TypedDict; each node returns a partial update that LangGraph merges into the state.',
    dotnet: 'ASP.NET Core: نموذج الطلب الذي يمر عبر السلسلة، أو Session/Scoped service داخل طلب واحد.',
  },
  {
    id: 'node',
    titleAr: 'العقدة (Node)',
    titleEn: 'Node',
    ar: 'دالة عادية تُسجَّل بـ add_node. تستقبل الحالة وتعيد قاموس تحديثات. في مشروعنا: validate_input وcheck_credentials وretrieve_context وgenerate_answer وغيرها.',
    en: 'A plain function registered with add_node. Takes the state, returns a dict of updates. In this project: validate_input, check_credentials, retrieve_context, generate_answer…',
    dotnet: 'ASP.NET Core: action method أو مكوّن middleware.',
  },
  {
    id: 'edge',
    titleAr: 'الحافة (Edge)',
    titleEn: 'Edge',
    ar: 'انتقال ثابت بين عقدتين. START وEND عقدتان وهميتان للدخول والخروج. سلسلة حواف غير مشروطة تساوي مساراً خطياً.',
    en: 'A fixed transition between nodes. START and END are virtual entry/exit nodes. A chain of unconditional edges is a linear path.',
    dotnet: 'ASP.NET Core: الترتيب الثابت للمكوّنات في pipeline.',
  },
  {
    id: 'conditional',
    titleAr: 'الحافة الشرطية والتوجيه',
    titleEn: 'Conditional edge / routing',
    ar: 'دالة تقرأ الحالة وتعيد اسم العقدة التالية أو END. مثال: route_after_credentials يعيد success أو error، وroute_after_assessment يقرر إنهاء الدورة أو تكرارها.',
    en: 'A function that reads the state and returns the next node name or END. Example: route_after_credentials returns success or error; route_after_assessment stops or repeats the cycle.',
    dotnet: 'ASP.NET Core: منطق اختيار الفرع التالي، مثل route constraints أو قرار داخل middleware.',
  },
  {
    id: 'stategraph',
    titleAr: 'StateGraph',
    titleEn: 'StateGraph',
    ar: 'الـ builder الذي يصف الرسم: تُمرَّر له الحالة، ثم تُضاف العقد والحواف. لا ينفّذ شيئاً بحد ذاته.',
    en: 'The builder that describes the graph: pass the state schema, then add nodes and edges. It runs nothing by itself.',
    dotnet: 'ASP.NET Core: WebApplicationBuilder قبل البناء.',
  },
  {
    id: 'compile',
    titleAr: 'التجميع (Compile)',
    titleEn: 'Compile',
    ar: 'compile() يتحقق من البنية (حواف تشير لعقد موجودة...) ويعيد كائناً قابلاً للتنفيذ. يمكن تمرير checkpointer أو إعدادات المقاطعة هنا.',
    en: 'compile() validates the structure and returns an executable runnable. A checkpointer or interrupt settings are passed here.',
    dotnet: 'ASP.NET Core: app.Build() الذي يثبّت الـ pipeline.',
  },
  {
    id: 'invoke',
    titleAr: 'الاستدعاء (Invoke)',
    titleEn: 'Invoke',
    ar: 'invoke(input) يشغّل الرسم مرة واحدة ويعيد الحالة النهائية. stream يعرض التحديثات خطوة بخطوة، وهو ما تستخدمه شاشة المخطط الحي عبر SSE.',
    en: 'invoke(input) runs the graph once and returns the final state. stream exposes step-by-step updates, which the live visualizer consumes over SSE.',
    dotnet: 'ASP.NET Core: إرسال طلب عبر pipeline موجود واستلام النتيجة.',
  },
  {
    id: 'linear',
    titleAr: 'المسار الخطي',
    titleEn: 'Linear workflow',
    ar: 'سلسلة حواف مباشرة دون تفرع: START → a → b → END. في مشروعنا: مسار greeting في تطبيق الأسئلة.',
    en: 'A straight chain without branches: START → a → b → END. In this project: the greeting path.',
    dotnet: 'ASP.NET Core: middleware يعمل دائماً بالترتيب.',
  },
  {
    id: 'cyclic',
    titleAr: 'الدورة وشرط الإنهاء',
    titleEn: 'Cyclic workflow & termination',
    ar: 'يمكن لعقدة أن تعيد التوجيه لعقدة سابقة، لكن يجب أن يوجد شرط إيقاف. في مشروعنا refine_query → retrieve_context مع حد أقصى محاولتين. وrecursion_limit (25 افتراضياً) شبكة أمان أخيرة.',
    en: 'A node may route back to an earlier node, but a stop condition is mandatory. Here: refine_query → retrieve_context, max 2 attempts. recursion_limit (25 by default) is the final safety net.',
    dotnet: 'ASP.NET Core: حلقة in-memory مع عدّاد محاولات، وRequestAborted كحد أعلى.',
  },
  {
    id: 'checkpoint',
    titleAr: 'التخزين والاستمرارية',
    titleEn: 'Checkpointing & persistence',
    ar: 'checkpointer يحفظ الحالة بعد كل خطوة تحت thread_id، ما يتيح الاستئناف وفحص التاريخ والتدخل البشري. InMemorySaver للذاكرة، SQLite/Postgres للاستمرار.',
    en: 'A checkpointer saves the state after every step under a thread_id, enabling resume, history inspection and human-in-the-loop. InMemorySaver for memory; SQLite/Postgres for persistence.',
    dotnet: 'ASP.NET Core: Session أو distributed cache بمفتاح جلسة، لكن مع تاريخ كامل لكل خطوة.',
  },
  {
    id: 'errors',
    titleAr: 'معالجة الأخطاء',
    titleEn: 'Error handling',
    ar: 'العقدة تحوّل الفشل المتوقع إلى تحديث حالة (رمز خطأ ورسالة آمنة)، ثم توجّه الحافة الشرطية إلى عقدة خطأ أو بديل. في الأسئلة: فشل Ollama يعيد إجابة حتمية مع سبب في الحالة.',
    en: 'Nodes convert expected failures into state updates (error code + safe message); conditional edges route to an error or fallback node. For QA, an Ollama failure yields a deterministic answer plus the reason.',
    dotnet: 'ASP.NET Core: try/catch داخل action، exception handler middleware، وسياسات retry.',
  },
  {
    id: 'langchain',
    titleAr: 'LangChain مقابل LangGraph',
    titleEn: 'LangChain vs LangGraph',
    ar: 'LangChain يوفّر تكاملات النماذج والرسائل والأدوات. LangGraph يوفّر طبقة التنسيق ذات الحالة والتوجيه والاستمرارية. في مشروعنا: LangGraph يدير الرسم، وLangChain (ChatOllama) يُستخدم داخل عقدة واحدة فقط.',
    en: 'LangChain provides model integrations, messages and tools. LangGraph provides the stateful orchestration layer. Here, LangGraph runs the graph and LangChain (ChatOllama) is used inside a single node.',
    dotnet: 'ASP.NET Core: LangChain أشبه بمكتبة عميل خارجية، وLangGraph أشبه بمحرك الـ pipeline.',
  },
  {
    id: 'ollama',
    titleAr: 'Ollama والنموذج المحلي',
    titleEn: 'Ollama and the local model',
    ar: 'Ollama خدمة HTTP محلية (http://localhost:11434) تشغّل النماذج على جهازك دون مفاتيح API. عقدة generate_answer تنادي llm_service الذي يفحص /api/tags ثم يستخدم ChatOllama. عند الفشل تعود إجابة حتمية من قاعدة المعرفة.',
    en: 'Ollama is a local HTTP service (http://localhost:11434) that runs models on your machine without API keys. The generate_answer node calls llm_service, which checks /api/tags then uses ChatOllama. On failure a deterministic knowledge-base answer is returned.',
    dotnet: 'ASP.NET Core: خدمة خارجية عبر HttpClient مع timeout ومعالجة أخطاء وfallback.',
  },
  {
    id: 'fastapi',
    titleAr: 'دور FastAPI',
    titleEn: 'The role of FastAPI',
    ar: 'FastAPI طبقة النقل: يتحقق من الحمولات عبر Pydantic، ثم يستدعي الرسوم المُجمَّعة ويعيد JSON أو بث SSE. منطق LangGraph لا يعيش في الراوتر.',
    en: 'FastAPI is the transport layer: validate payloads with Pydantic, call the compiled graphs and return JSON or SSE. LangGraph logic never lives in the router.',
    dotnet: 'ASP.NET Core: طبقة الـ Controllers/Minimal APIs فوق الخدمات.',
  },
]

export function LearningPage() {
  const { t } = useLanguage()

  return (
    <section>
      <PageHeading title={t('learning.title')} subtitle={t('learning.subtitle')} />
      <p className="page-text">{t('learning.intro')}</p>

      <Accordion className="learning-accordion">
        {CONCEPTS.map((concept) => (
          <AccordionItem
            key={concept.id}
            title={`${concept.titleAr} — ${concept.titleEn}`}
          >
            <p className="learning-text" dir="rtl">
              {concept.ar}
            </p>
            <p className="learning-text" dir="ltr">
              {concept.en}
            </p>
            <Tag type="cool-gray">{concept.dotnet}</Tag>
          </AccordionItem>
        ))}
      </Accordion>
    </section>
  )
}
