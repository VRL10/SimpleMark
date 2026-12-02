<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '@/services/api'
import AppHeader from '@/components/shared/AppHeader.vue'
import ResumoDia from '@/components/shared/resumoDia.vue'
import ProximoAtendimento from '@/components/shared/proximoAtendimento.vue'
import AgendaHoje from '@/components/shared/agendaHoje.vue'
import CalendarioMensal from '@/components/shared/calendario.vue'

const router = useRouter()

const hoje = new Date()
const dataSelecionada = ref(hoje)
const mesVisivel = ref({ ano: hoje.getFullYear(), mes: hoje.getMonth() + 1 })

const profissional = ref(null)
const usuario = ref(null)
const vinculos = ref([])
const valoresPorEspecialidade = ref({})
const resumo = ref({ total_agendados: 0, faturamento_previsto: 0 })
const proximo = ref(null)
const agenda = ref([])
const horariosDoDia = ref([])
const diasComConsultas = ref([])
const diasComHorarios = ref([])
const consultasDoMes = ref([])
const horariosDoMes = ref([])
const fotoComErro = ref(false)
const carregando = ref(false)
const erro = ref(null)
const erroValores = ref(null)
const erroHorarios = ref(null)
let seqMes = 0

const DIAS = ['Domingo', 'Segunda-feira', 'Terça-feira', 'Quarta-feira', 'Quinta-feira', 'Sexta-feira', 'Sábado']
const MESES = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro']

// "Segunda-feira, 18 de Novembro"
const dataTexto = computed(() => {
  const d = dataSelecionada.value
  return `${DIAS[d.getDay()]}, ${d.getDate()} de ${MESES[d.getMonth()]}`
})

const iniciais = computed(() =>
  (profissional.value?.nome ?? '')
    .replace(/^dra?\.?\s+/i, '')
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join(''),
)

const hhmm = (s) => (s ? s.slice(0, 5) : '')
const toISODate = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

function normalizarConsulta(consulta, horarios) {
  const inicio = new Date(`${consulta.data}T${consulta.hora}`)
  const horaFim = horarios.get(`${consulta.id_esp_prof}:${consulta.hora}`)
  const fim = horaFim
    ? new Date(`${consulta.data}T${horaFim}`)
    : new Date(inicio.getTime() + 30 * 60 * 1000)

  return {
    id: consulta.id_consulta,
    id_esp_prof: consulta.id_esp_prof,
    inicio: `${consulta.data}T${consulta.hora}`,
    fim: `${toISODate(fim)}T${String(fim.getHours()).padStart(2, '0')}:${String(fim.getMinutes()).padStart(2, '0')}:00`,
    paciente_nome: consulta.paciente.nome,
    tipo: consulta.tipo,
    status: consulta.status,
    especialidade: consulta.especialidade,
  }
}

function atualizarDia() {
  const dataAlvo = toISODate(dataSelecionada.value)
  const consultas = consultasDoMes.value.filter(
    (consulta) => consulta.data === dataAlvo && !['cancelada', 'cancelado'].includes(consulta.status),
  )
  const slotsDoDia = horariosDoMes.value.filter((h) => h.data_consulta === dataAlvo)
  const horarios = new Map(
    slotsDoDia.map((horario) => [`${horario.id_esp_prof}:${horario.hora_inicio}`, horario.hora_fim]),
  )
  horariosDoDia.value = slotsDoDia.map((horario) => ({
    id: horario.id_horario,
    inicio: hhmm(horario.hora_inicio),
    fim: hhmm(horario.hora_fim),
    ocupado: horario.ocupado,
    especialidade: horario.especialidade,
  }))
  const atendimentos = consultas.map((consulta) => normalizarConsulta(consulta, horarios))
  const finalizados = ['realizada', 'realizado']
  const agora = new Date()

  agenda.value = atendimentos
  resumo.value = {
    total_agendados: atendimentos.length,
    faturamento_previsto: consultas.reduce((total, consulta) => {
      if (finalizados.includes(consulta.status)) return total
      return total + (valoresPorEspecialidade.value[consulta.especialidade] ?? 0)
    }, 0),
  }
  const indiceProximo = consultas.findIndex(
    (consulta) =>
      !finalizados.includes(consulta.status) &&
      new Date(`${consulta.data}T${consulta.hora}`) >= agora,
  )
  proximo.value = indiceProximo >= 0 ? atendimentos[indiceProximo] : null
}

async function carregarPerfil() {
  carregando.value = true
  erro.value = null
  try {
    const { data: conta } = await api.get('/api/v1/auth/eu')
    if (conta.perfil !== 'profissional' || !conta.id_profissional) {
      throw new Error('Esta página está disponível apenas para profissionais.')
    }
    usuario.value = conta
    profissional.value = {
      nome: conta.nome,
      foto_url: api.url(`/profissionais/buscar-imagem-profissional/${conta.id}`),
    }

    try {
      const { data: perfil } = await api.get(
        `/profissionais/buscar-info-profissional/${conta.id}`,
      )
      vinculos.value = perfil.especialidade
        .filter((item) => item.id_esp_prof != null)
        .map((item) => ({ id_esp_prof: item.id_esp_prof, nome: item.nome }))
      valoresPorEspecialidade.value = Object.fromEntries(
        perfil.especialidade.map((item) => [item.nome, Number(item.valor)]),
      )
    } catch (e) {
      vinculos.value = []
      valoresPorEspecialidade.value = {}
      erroValores.value = `Não foi possível carregar os valores das especialidades: ${e.message}`
    }
    await carregarMes()
  } catch (e) {
    erro.value = e.message || 'Não foi possível carregar o perfil do profissional.'
  } finally {
    carregando.value = false
  }
}

async function carregarMes() {
  if (!usuario.value?.id_profissional) return
  const minhaSeq = ++seqMes
  carregando.value = true
  erro.value = null
  erroHorarios.value = null
  try {
    const ano = mesVisivel.value.ano
    const mes = mesVisivel.value.mes
    const primeiroDia = new Date(ano, mes - 1, 1)
    const ultimoDia = new Date(ano, mes, 0)
    const dataInicio = toISODate(primeiroDia)
    const dataFim = toISODate(ultimoDia)

    const [{ data }, respostasHorarios] = await Promise.all([
      api.get(
        `/api/v1/consultas_profissionais/${usuario.value.id_profissional}/consultas`,
        {
          params: {
            status: '',
            data_inicio: dataInicio,
            data_fim: dataFim,
          },
        },
      ),
      Promise.allSettled(
        vinculos.value.map((v) =>
          api.get('/profissional/horarios', {
            params: {
              id_esp_prof: v.id_esp_prof,
              data_inicio: dataInicio,
              data_fim: dataFim,
            },
          }),
        ),
      ),
    ])

    if (minhaSeq !== seqMes) return

    consultasDoMes.value = data
    diasComConsultas.value = [
      ...new Set(
        data
          .filter((consulta) => !['cancelada', 'cancelado'].includes(consulta.status))
          .map((consulta) => Number(consulta.data.slice(8, 10))),
      ),
    ]

    const listaHorarios = []
    respostasHorarios.forEach((resultado, indice) => {
      if (resultado.status === 'rejected') {
        erroHorarios.value =
          resultado.reason.message || 'Não foi possível carregar os horários cadastrados.'
        return
      }
      const espNome = vinculos.value[indice]?.nome ?? ''
      for (const h of resultado.value.data) {
        listaHorarios.push({ ...h, especialidade: espNome })
      }
    })
    horariosDoMes.value = listaHorarios.sort((a, b) =>
      `${a.data_consulta} ${a.hora_inicio}`.localeCompare(`${b.data_consulta} ${b.hora_inicio}`),
    )
    diasComHorarios.value = [
      ...new Set(horariosDoMes.value.map((h) => Number(h.data_consulta.slice(8, 10)))),
    ]

    atualizarDia()
  } catch (e) {
    if (minhaSeq === seqMes) {
      erro.value = e.message || 'Não foi possível carregar os horários e consultas.'
    }
  } finally {
    if (minhaSeq === seqMes) carregando.value = false
  }
}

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

// A tela de atendimento embute a sala do Jitsi da consulta (?consulta=<id>)
function entrarNaChamada(id) {
  router.push({ name: 'chamadaDoAtendimento', query: { consulta: id } })
}

// Novos horários de atendimento são cadastrados na configuração de agenda
const adicionarConsulta = () => router.push({ name: 'configuracaoAgendaDoProfissional' })


watch(dataSelecionada, atualizarDia)
watch(mesVisivel, carregarMes)

onMounted(carregarPerfil)
</script>

<template>
  <div class="flex min-h-screen flex-col bg-[#f8faff]">
    <AppHeader />

    <main class="mx-auto flex w-full max-w-300 flex-1 flex-col gap-6 px-4 pb-8 sm:px-6 sm:pb-12 lg:px-12">
      <header class="flex flex-col items-stretch justify-between gap-4 sm:flex-row sm:items-center">
        <div class="flex min-w-0 items-center gap-3">
          <div class="relative h-12 w-12 shrink-0">
            <img
              v-if="profissional?.foto_url && !fotoComErro"
              :src="api.url(profissional.foto_url)"
              alt=""
              class="h-full w-full rounded-full bg-gray-200 object-cover"
              @error="fotoComErro = true"
            />
            <div
              v-else
              class="flex h-full w-full items-center justify-center rounded-full bg-[#0b2f5b] text-sm font-bold text-white"
            >
              {{ iniciais }}
            </div>
          </div>
          <div class="min-w-0">
            <p class="text-[10px] font-semibold tracking-wider text-gray-500">PORTAL DO MÉDICO</p>
            <h1 class="break-words text-2xl font-bold text-[#0b2f5b]">{{ profissional?.nome }}</h1>
          </div>
        </div>

        <button
          type="button"
          class="flex w-full cursor-pointer items-center justify-center gap-2 rounded-lg bg-[#0b2f5b] px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#12407a] sm:w-auto sm:px-5"
          @click="adicionarConsulta"
        >
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="10" /><path d="M8 12h8M12 8v8" />
          </svg>
          Adicionar Consulta
        </button>
      </header>

      <p
        v-if="erro || erroValores || erroHorarios"
        class="text-sm text-red-700"
        role="alert"
      >
        {{ erro || erroValores || erroHorarios }}
      </p>

      <ResumoDia :data="dataSelecionada" :data-texto="dataTexto" :resumo="resumo" />

      <ProximoAtendimento :atendimento="proximo" @entrar="entrarNaChamada" />

      <div class="grid grid-cols-1 items-start gap-6 lg:grid-cols-[1.6fr_1fr]">
        <div class="flex flex-col gap-6">
          <AgendaHoje :data-texto="dataTexto" :agenda="agenda" :carregando="carregando" />

          <section class="rounded-xl border border-[#e5e9f2] bg-white p-5">
            <div class="mb-3 flex flex-col items-start justify-between gap-2 sm:flex-row sm:items-center sm:gap-4">
              <div>
                <h3 class="font-bold text-[#0b2f5b]">Horários Cadastrados no Dia</h3>
                <p class="mt-0.5 text-[11px] text-gray-500">
                  {{ dataTexto }} • {{ horariosDoDia.length }}
                  {{ horariosDoDia.length === 1 ? 'faixa cadastrada' : 'faixas cadastradas' }}
                </p>
              </div>
              <button
                type="button"
                class="shrink-0 cursor-pointer text-[11px] font-bold text-[#0b2f5b] hover:underline"
                @click="adicionarConsulta"
              >
                Gerenciar horários ›
              </button>
            </div>

            <p v-if="carregando" class="text-xs text-gray-500">Carregando...</p>
            <p
              v-else-if="!horariosDoDia.length"
              class="rounded-lg bg-[#f1f4fa] p-4 text-center text-[11px] text-gray-500"
            >
              Nenhum horário cadastrado para esta data.
            </p>
            <ul v-else class="flex flex-col gap-2">
              <li
                v-for="h in horariosDoDia"
                :key="h.id"
                class="flex flex-wrap items-center justify-between gap-2 rounded-md bg-[#eef2ff] px-4 py-2.5"
              >
                <span class="text-xs font-bold text-[#0b2f5b]">{{ h.inicio }} - {{ h.fim }}</span>
                <span class="flex flex-wrap items-center justify-end gap-2">
                  <span v-if="h.especialidade" class="rounded-md bg-[#f6f8fe] px-2 py-0.5 text-[10px] text-slate-600">
                    {{ h.especialidade }}
                  </span>
                  <span
                    class="rounded-md px-2 py-0.5 text-[10px] font-semibold"
                    :class="h.ocupado ? 'bg-[#0b2f5b] text-white' : 'bg-emerald-100 text-emerald-800'"
                  >
                    {{ h.ocupado ? 'Reservado' : 'Disponível' }}
                  </span>
                </span>
              </li>
            </ul>
          </section>
        </div>

        <CalendarioMensal
          v-model:data="dataSelecionada"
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
    </main>
  </div>
</template>