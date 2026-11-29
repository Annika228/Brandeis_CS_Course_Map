# Suggested map changes - term 1271, scraped 2026-11-29

These changes apply to `currentCourseMap.html`.

- 25 courses offered this term
- On the map but not offered this term: 30

- The source map has no `OFFERED` block; no offered-list edit will be applied.

## 1. New courses to add to the COURSES array
These approved entries will be added to the generated map. Check each `desc:` because the scraper guesses the description.

```javascript
  {id:'109a', code:'COSI 109A', name:'Introduction to Generative Artificial Intelligence', track:'ai_ml', pAnd:[], pOr:['10a','12b','13a'], core:'', entry:False, note:'COSI 10a, 12b, or 13a', desc:'Offers a comprehensive introduction to generative artificial intelligence (Gen AI) for students with some programming experience, providing a technical overview of the interdisciplinary methods required to construct and use Gen AI systems. Gen AI is discussed in the context of both past and present methods for AI and explored from the perspectives of users and system developers. The course readings cover past and current events related to AI and its impact. Ethical considerations are discussed throughout, and the course concludes with an exploration of the impacts of Gen AI systems on society and possible futures for AI. Students will learn to build and experiment with each of the major components of Gen AI systems (prompts, tools, and functions, etc.) on top of existing large language models. Students will complete a substantial final project demonstrating mastery of Gen AI systems. Usually offered every year.', tags:[]},
  {id:'122a', code:'COSI 122A', name:'Computer Architecture', track:'systems', pAnd:['12b'], pOr:[], core:'', entry:False, note:'COSI 12b', desc:'Explores the internal organization and operation of modern computer systems, from binary data representation to the execution of high-level programs on contemporary hardware. Students develop a systems-level understanding of the interaction between hardware and software, memory management, and performance optimization, while learning why computer architecture is essential for building efficient, reliable, and high-performance computing systems. Usually offered every year.', tags:[]},
  {id:'137a', code:'COSI 137A', name:'Agentic Programming', track:'ai_ml', pAnd:[], pOr:['21a','109a','114a'], core:'', entry:False, note:'COSI 21a, COSI 109a, or COSI 114a, and graduate or advanced undergraduate standing in Computer Science', desc:'Introduces the design and development of autonomous AI agents using large language models. Topics include reasoning and planning, tool use, retrieval-augmented generation, memory, workflow orchestration, multi-agent systems, evaluation, and safety. Students build and evaluate agentic systems through programming assignments and a final project. Usually offered every year.', tags:[]},
  {id:'217b', code:'COSI 217B', name:'System Design for Machine Learning and Natural Language Processing', track:'ai_ml', pAnd:[], pOr:['115b','123a','165b'], core:'', entry:False, note:'At least one of the following: COSI 115b, COSI 123a, or COSI 165b', desc:'', tags:[]},
```

## 2. Prerequisite edits for courses already on the map
- **COSI 12B** (registrar: "COSI 10a or successful completion of the COSI online placement exam")
  - was: `pAnd:[], pOr:[]`
  - now: `pAnd:[], pOr:[]`
- **COSI 141A** (registrar: "COSI 131a and a working knowledge of Python and C programming")
  - was: `pAnd:['131a'], pOr:[]`
  - now: `pAnd:['131a'], pOr:[]`
- **COSI 230B** (registrar: "Either COSI 115b, or COSI 114a plus concurrent enrollment in COSI 115b")
  - was: `pAnd:[], pOr:['115b']`
  - now: `pAnd:[], pOr:['115b']`
