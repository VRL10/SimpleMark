<script setup>
import { ref, watch, onMounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import api from '@/services/api'
import AppHeader from '@/components/shared/AppHeader.vue'
import BackLink from '@/components/shared/BackLink.vue'
import CardEspecialidadeValor from '@/components/shared/CardespecialidadeValor.vue'
import FaixasHorario from '@/components/shared/Faixashorario.vue'
import HorariosAgendados from '@/components/shared/HorariosAgendados.vue'
import CalendarioMensal from '@/components/shared/calendario.vue'

const router = useRouter()

const hoje = new Date()
const dataSelecionada = ref(hoje)
const mesVisivel = ref({ ano: hoje.getFullYear(), mes: hoje.getMonth() + 1 })

const especialidades = ref([])
const especialidadeId = ref(null)
const valor = ref(0)

const faixas = ref([])
// Repetição semanal das faixas novas: null (só o dia selecionado) ou { diasSemana, ate }
const repeticao = ref(null)
const sucesso = ref(null)
const horarios = ref([])
const diasComConsultas = ref([])
const diasComHorarios = ref([])

const carregandoHorarios = ref(false)
const salvandoFaixas = ref(false)
const erro = ref(null)
const user = ref(null)
const pronto = ref(false)
let seqFaixas = 0
let seqCalendario = 0

const hhmm = (s) => (s ? s.slice(0, 5) : '')
const toISODate = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

// ---------- Especialidade e valor ----------
async function carregarEspecialidades() {
  const { data } = await api.get(`/profissionais/buscar-info-profissional/${user.value.id}`)
  especialidades.value = data.especialidade.map((especialidade) => ({
    id: especialidade.id_especialidade,
    id_esp_prof: especialidade.id_esp_prof,
    nome: especialidade.nome,
    valor_consulta: Number(especialidade.valor),
  }))
  if (especialidades.value.length) especialidadeId.value = especialidades.value[0].id
}

watch(especialidadeId, (id) => {
  const esp = especialidades.value.find((e) => String(e.id) === String(id))
  valor.value = Number(esp?.valor_consulta ?? 0)
})

async function salvarValor() {
  const esp = especialidades.value.find((e) => String(e.id) === String(especialidadeId.value))
  if (!esp) return
  try {
    await api.put('/profissionais/alterar-valor-consulta', {
      id_usuario: user.value.id,
      id_especialidade: esp.id,
      valor_consulta: valor.value,
    })
    esp.valor_consulta = valor.value
    erro.value = null
  } catch (e) {
    erro.value = e.message || 'Não foi possível salvar o valor da consulta.'
  }
}

const gerenciarEspecialidades = () => router.push({ name: 'gerenciarContaDoProfissional', query: { aba: 'perfil' } })

// ---------- Faixas e horários do dia ----------
async function carregarFaixas() {
  const minhaSeq = ++seqFaixas
  const especialidade = especialidades.value.find(
    (item) => String(item.id) === String(especialidadeId.value),
  )
  if (!especialidade) {
    faixas.value = []
    horarios.value = []
    return
  }

  faixas.value = []
  horarios.value = []
  carregandoHorarios.value = true
  try {
    const { data } = await api.get('/profissional/horarios', {
      params: {
        id_esp_prof: especialidade.id_esp_prof,
        data: toISODate(dataSelecionada.value),
      },
    })
    if (minhaSeq !== seqFaixas) return
    horarios.value = data.map((horario) => ({
      id: horario.id_horario,
      inicio: hhmm(horario.hora_inicio),
      fim: hhmm(horario.hora_fim),
      ocupado: horario.ocupado,
      especialidade: especialidade.nome,
    }))
    faixas.value = horarios.value.map((horario) => ({
      key: String(horario.id),
      inicio: horario.inicio,
      fim: horario.fim,
      ocupado: horario.ocupado,
    }))
    erro.value = null
  } catch (e) {
    if (minhaSeq === seqFaixas) erro.value = e.message || 'Não foi possível carregar os horários.'
  } finally {
    if (minhaSeq === seqFaixas) carregandoHorarios.value = false
  }
}

async function carregarCalendario() {
  if (!user.value?.id_profissional) return
  const minhaSeq = ++seqCalendario
  try {
    const primeiroDia = new Date(mesVisivel.value.ano, mesVisivel.value.mes - 1, 1)
    const ultimoDia = new Date(mesVisivel.value.ano, mesVisivel.value.mes, 0)
    const dataInicio = toISODate(primeiroDia)
    const dataFim = toISODate(ultimoDia)
    const especialidade = especialidades.value.find(
      (item) => String(item.id) === String(especialidadeId.value),
    )

    const [{ data: consultas }, respHorarios] = await Promise.all([
      api.get(`/api/v1/consultas_profissionais/${user.value.id_profissional}/consultas`, {
        params: {
          status: '',
          data_inicio: dataInicio,
          data_fim: dataFim,
        },
      }),
      especialidade
        ? api.get('/profissional/horarios', {
            params: {
              id_esp_prof: especialidade.id_esp_prof,
              data_inicio: dataInicio,
              data_fim: dataFim,
            },
          })
        : Promise.resolve({ data: [] }),
    ])

    if (minhaSeq !== seqCalendario) return

    diasComConsultas.value = [
      ...new Set(
        consultas
          .filter((consulta) => !['cancelada', 'cancelado'].includes(consulta.status))
          .map((consulta) => Number(consulta.data.slice(8, 10))),
      ),
    ]
    diasComHorarios.value = [
      ...new Set(respHorarios.data.map((horario) => Number(horario.data_consulta.slice(8, 10)))),
    ]
  } catch (e) {
    if (minhaSeq === seqCalendario) erro.value = e.message || 'Não foi possível carregar o calendário.'
  }
}

// Limite de uma repetição (evita gerar a agenda de anos por engano)
const MAX_DIAS_REPETICAO = 366

/**
 * Datas (YYYY-MM-DD) da repetição semanal: do dia selecionado até `ate`,
 * só nos dias da semana escolhidos (0 = domingo ... 6 = sábado) e nunca no passado.
 * Devolve uma mensagem de erro (string) quando a repetição é inválida.
 */
function datasDaRepeticao(inicioRepeticao, { diasSemana, ate }) {
  if (!diasSemana.length) return 'Escolha ao menos um dia da semana para repetir.'
  if (!ate) return 'Informe até quando o horário deve se repetir.'

  const [ano, mes, dia] = ate.split('-').map(Number)
  const fimRepeticao = new Date(ano, mes - 1, dia)
  const atual = new Date(inicioRepeticao.getFullYear(), inicioRepeticao.getMonth(), inicioRepeticao.getDate())
  if (fimRepeticao < atual) return 'A data final da repetição deve ser depois do dia selecionado.'

  const limite = new Date(atual)
  limite.setDate(limite.getDate() + MAX_DIAS_REPETICAO)
  if (fimRepeticao > limite) return 'A repetição pode ir no máximo até 1 ano a partir do dia selecionado.'

  const hoje = new Date()
  hoje.setHours(0, 0, 0, 0)
  const datas = []
  for (; atual <= fimRepeticao; atual.setDate(atual.getDate() + 1)) {
    if (atual >= hoje && diasSemana.includes(atual.getDay())) datas.push(toISODate(atual))
  }
  return datas.length ? datas : 'Nenhum dia do período cai nos dias da semana escolhidos.'
}

async function salvarFaixas() {
  if (salvandoFaixas.value) return

  const esp = especialidades.value.find(
    (item) => String(item.id) === String(especialidadeId.value),
  )
  if (!esp) {
    erro.value = 'Nenhuma especialidade vinculada para cadastrar horários.'
    return
  }

  erro.value = null
  sucesso.value = null

  if (faixas.value.some((f) => (f.inicio && !f.fim) || (!f.inicio && f.fim))) {
    erro.value = 'Preencha o horário de início e término de todas as faixas.'
    return
  }

  const porId = new Map(horarios.value.map((horario) => [String(horario.id), horario]))
  const preenchidas = faixas.value.filter((f) => f.inicio && f.fim)
  const existentes = preenchidas.filter((faixa) => porId.has(faixa.key))
  const novos = preenchidas.filter((faixa) => !porId.has(faixa.key))
  const removidos = horarios.value.filter(
    (horario) => !faixas.value.some((faixa) => faixa.key === String(horario.id)),
  )
  const alterados = existentes.filter((faixa) => {
    const anterior = porId.get(faixa.key)
    return faixa.inicio !== anterior.inicio || faixa.fim !== anterior.fim
  })

  if ([...novos, ...alterados].some((f) => f.inicio >= f.fim)) {
    erro.value = 'O horário final deve ser depois do horário inicial.'
    return
  }

  if (!removidos.length && !alterados.length && !novos.length) {
    if (faixas.value.some((f) => !f.inicio && !f.fim)) {
      erro.value = 'Preencha o horário de início e término antes de confirmar.'
    } else if (!faixas.value.length && !horarios.value.length) {
      erro.value = 'Adicione um horário antes de confirmar.'
    } else {
      erro.value = 'Nenhuma alteração para salvar.'
    }
    return
  }

  if (alterados.some((f) => porId.get(f.key).ocupado) || removidos.some((horario) => horario.ocupado)) {
    erro.value = 'Horários já reservados não podem ser alterados ou removidos.'
    await carregarFaixas()
    return
  }

  // Faixas novas vão para o dia selecionado ou para todos os dias da repetição semanal
  let datasNovas = [toISODate(dataSelecionada.value)]
  if (novos.length) {
    datasNovas = repeticao.value
      ? datasDaRepeticao(dataSelecionada.value, repeticao.value)
      : [toISODate(dataSelecionada.value)]
    if (typeof datasNovas === 'string') {
      erro.value = datasNovas
      return
    }
  }

  salvandoFaixas.value = true
  try {
    for (const horario of removidos) {
      await api.delete(`/profissional/horarios/${horario.id}`)
    }
    for (const faixa of alterados) {
      const anterior = porId.get(faixa.key)
      await api.put(`/profissional/horarios/${anterior.id}`, {
        hora_inicio: faixa.inicio,
        hora_fim: faixa.fim,
      })
    }

    let criados = 0
    if (novos.length) {
      const { data: resposta } = await api.post('/profissional/horarios', {
        id_esp_prof: esp.id_esp_prof,
        datas: datasNovas,
        lista_horarios: novos.map((faixa) => ({
          hora_inicio: faixa.inicio,
          hora_fim: faixa.fim,
        })),
      })
      criados = resposta?.criados ?? novos.length
    }

    erro.value = null
    if (novos.length && criados === 0 && !removidos.length && !alterados.length) {
      erro.value = 'Esse horário já está cadastrado para as datas selecionadas.'
    } else if (novos.length && datasNovas.length > 1) {
      sucesso.value = `Horário adicionado em ${datasNovas.length} dias.`
    } else {
      sucesso.value = 'Horário salvo com sucesso!'
    }

    await Promise.all([carregarFaixas(), carregarCalendario()])
  } catch (e) {
    erro.value = e.message || 'Não foi possível salvar as faixas de horário.'
    await carregarFaixas()
  } finally {
    salvandoFaixas.value = false
  }
}

async function bloquearHorario(h) {
  if (h.ocupado) {
    erro.value = 'Horários já reservados não podem ser bloqueados.'
    return
  }
  try {
    await api.delete(`/profissional/horarios/${h.id}`)
    erro.value = null
    sucesso.value = 'Horário removido com sucesso!'
    await Promise.all([carregarFaixas(), carregarCalendario()])
  } catch (e) {
    erro.value = e.message || 'Não foi possível bloquear o horário.'
  }
}

// ---------- Calendário ----------
function mudarMes(delta) {
  let { ano, mes } = mesVisivel.value
  mes += delta
  if (mes < 1) { mes = 12; ano-- }
  if (mes > 12) { mes = 1; ano++ }
  mesVisivel.value = { ano, mes }
}

function irParaHoje() {
  const h = new Date()
  mesVisivel.value = { ano: h.getFullYear(), mes: h.getMonth() + 1 }
  dataSelecionada.value = h
}

watch(dataSelecionada, (nova) => {
  if (!pronto.value) return
  erro.value = null
  sucesso.value = null
  const ano = nova.getFullYear()
  const mes = nova.getMonth() + 1
  if (mesVisivel.value.ano !== ano || mesVisivel.value.mes !== mes) {
    mesVisivel.value = { ano, mes }
  }
  carregarFaixas()
})
watch(especialidadeId, () => {
  if (!pronto.value) return
  erro.value = null
  sucesso.value = null
  Promise.all([carregarFaixas(), carregarCalendario()])
})
watch(mesVisivel, () => {
  if (!pronto.value) return
  carregarCalendario()
})


onMounted(async () => {
  try {
    const { data } = await api.get('/api/v1/auth/eu')
    if (data.perfil !== 'profissional' || !data.id_profissional) {
      throw new Error('Esta página está disponível apenas para profissionais.')
    }
    user.value = { ...data, name: data.nome, role: 'Profissional' }
    await carregarEspecialidades()
    await nextTick()
    pronto.value = true
    await Promise.all([carregarFaixas(), carregarCalendario()])
  } catch (e) {
    erro.value = e.message || 'Não foi possível carregar o perfil.'
  }
})
</script>

<template>
  <div class="flex min-h-screen flex-col bg-[#f8faff]">
    <AppHeader />

    <main class="mx-auto flex w-full max-w-300 flex-1 flex-col gap-6 px-4 pb-8 sm:px-6 sm:pb-12 lg:px-12">
      <BackLink />
      <h1 class="text-2xl font-bold tracking-tight text-[#0b2f5b] sm:text-3xl md:text-4xl">
        Configuração de Agenda e Consultas
      </h1>

      <p v-if="erro" class="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-700" role="alert">
        {{ erro }}
      </p>
      <p v-if="sucesso" class="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-700">
        {{ sucesso }}
      </p>

      <CardEspecialidadeValor
        v-model:especialidade-id="especialidadeId"
        v-model:valor="valor"
        :especialidades="especialidades"
        @salvar-valor="salvarValor"
        @gerenciar="gerenciarEspecialidades"
      />

    <section class="rounded-xl bg-white p-6 shadow-[0_2px_12px_rgba(11,47,91,0.08)]">
      <div class="mb-6 flex items-center gap-3 border-b border-[#eef0f6] pb-4">
        <div class="flex h-8 w-8 items-center justify-center rounded-lg bg-[#eef2ff] text-[#0b2f5b]">
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="4" width="18" height="18" rx="2" /><path d="M16 2v4M8 2v4M3 10h18" />
          </svg>
        </div>
        <div>
          <h2 class="text-base text-[#0b2f5b]">Dias de Atendimento e Faixas de Horário</h2>
          <p class="text-[11px] text-gray-500">Selecione sua disponibilidade</p>
        </div>
      </div>

      <div class="grid grid-cols-1 items-start gap-8 lg:grid-cols-[1.45fr_1fr]">
        <div class="flex flex-col gap-6">
          <FaixasHorario
            v-model:faixas="faixas"
            v-model:repeticao="repeticao"
            :data="dataSelecionada"
            :salvando="salvandoFaixas"
            @salvar="salvarFaixas"
          />
          <p v-if="erro" class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700" role="alert">
            {{ erro }}
          </p>
          <p v-if="sucesso" class="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-700">
            {{ sucesso }}
          </p>
          <HorariosAgendados
            :horarios="horarios"
            :carregando="carregandoHorarios"
            @bloquear="bloquearHorario"
          />
        </div>

        <CalendarioMensal
          v-model:data="dataSelecionada"
          variante="suave"
          :ano="mesVisivel.ano"
          :mes="mesVisivel.mes"
          :dias-marcados="diasComConsultas"
          :dias-disponiveis="diasComHorarios"
          legenda-disponiveis="Com horários cadastrados"
          @mes-anterior="mudarMes(-1)"
          @mes-seguinte="mudarMes(1)"
          @hoje="irParaHoje"
        />
      </div>
      </section>
    </main>
  </div>
</template>