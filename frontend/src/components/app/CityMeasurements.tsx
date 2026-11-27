import { Link, useNavigate, useSearch } from "@tanstack/react-router"
import { useLayoutEffect, useRef } from "react"
import {
  ArrowLeft01Icon,
  ArrowRight01Icon,
  CloudMidRainIcon,
  DropletIcon,
  TemperatureIcon,
  WaterfallDown01Icon,
  Wind,
} from "@hugeicons/core-free-icons"

import { useI18n } from "@/i18n/use-i18n"
import type {
  Discovery,
  NearbyStation,
  Reading,
  Topic,
} from "@/services/discovery-api"
import { ConditionAssessment } from "./ConditionAssessment"
import { AirDetails } from "./AirDetails"
import { MeasurementDetails } from "./MeasurementDetails"
import { ProductIcon } from "./ProductIcon"
import {
  airClassKeys,
  airTypeKeys,
  airSettingKeys,
  topicExplanationKeys,
  topicKeys,
} from "./discovery-topics"

const icons = {
  water: DropletIcon,
  discharge: WaterfallDown01Icon,
  rainfall: CloudMidRainIcon,
  temperature: TemperatureIcon,
  air: Wind,
}

const accent = {
  water: "bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300",
  discharge: "bg-cyan-100 text-cyan-800 dark:bg-cyan-950 dark:text-cyan-300",
  rainfall:
    "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300",
  temperature:
    "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300",
  air: "bg-violet-100 text-violet-800 dark:bg-violet-950 dark:text-violet-300",
}

const providers = {
  pegelonline: "PEGELONLINE",
  dwd: "DWD",
  uba: "UBA",
}

const topics = Object.keys(topicKeys) as Topic[]

export function ReadingValue({
  topic,
  reading,
}: {
  topic: Topic
  reading: Reading
}) {
  const { t, number } = useI18n()
  if (topic === "air") return t(airClassKeys[reading.value] ?? "unavailable")
  return (
    <>
      {number(reading.value)}{" "}
      <span className="text-[0.65em] font-medium">{reading.unit}</span>
    </>
  )
}

function StationLocation({
  station,
  includeProvider = false,
}: {
  station: NearbyStation
  includeProvider?: boolean
}) {
  const { t, number } = useI18n()
  const provider =
    providers[station.source as keyof typeof providers] ?? station.source
  const relation = station.inArea === true ? t("insideAreaShort") : null
  const distance =
    station.distanceKm == null
      ? null
      : t("stationDistanceFromPlace", { distance: number(station.distanceKm) })
  return [includeProvider ? provider : null, station.river, relation, distance]
    .filter(Boolean)
    .join(" · ")
}

function ReadingAge({
  reading,
  compact = false,
}: {
  reading: Reading
  compact?: boolean
}) {
  const { t, relativeMinutes, time } = useI18n()
  return (
    <span
      className={`mt-1 flex flex-wrap items-center gap-x-1.5 text-xs text-muted-foreground ${compact ? "justify-end" : ""}`}
    >
      {reading.status !== "current" && (
        <span
          className={
            compact
              ? "sr-only"
              : "font-medium text-amber-800 dark:text-amber-300"
          }
        >
          {t("conditionStale")} ·
        </span>
      )}
      <time
        className={
          compact && reading.status !== "current"
            ? "text-amber-800 dark:text-amber-300"
            : undefined
        }
        dateTime={reading.observedAt}
        title={time(reading.observedAt)}
      >
        {relativeMinutes(-reading.ageMinutes)}
      </time>
    </span>
  )
}

function TopicDetail({
  placeId,
  topic,
  primary,
  nearby,
  radius,
  airStatus,
  select,
  inspect,
}: {
  placeId: string
  topic: Topic
  primary?: NearbyStation
  nearby: NearbyStation[]
  radius: number
  airStatus?: Discovery["meta"]
  inspect: (topic: Topic, trigger: HTMLButtonElement) => void
  select: (id: string) => void
}) {
  const { t, number } = useI18n()
  const reading = primary?.readings[topic]
  const alternatives = nearby.filter(
    (station) => station.id !== primary?.id && station.readings[topic]
  )
  const source = airStatus?.source
  const airMessage =
    topic === "air" && source?.status === "not_imported"
      ? "airNotImported"
      : topic === "air" && source?.status === "running" && !source.lastSuccess
        ? "airImportRunning"
        : topic === "air" && source?.status === "failed"
          ? "airImportFailed"
          : null

  return (
    <article className="min-w-0">
      <h3 className="flex items-center gap-2 text-lg leading-tight font-semibold text-foreground">
        <span
          className={`grid size-7 shrink-0 place-items-center rounded-md ${accent[topic]}`}
        >
          <ProductIcon icon={icons[topic]} size={16} />
        </span>
        {t(topicKeys[topic])}
      </h3>
      {reading && primary ? (
        <>
          <ConditionAssessment stationId={primary.id} topic={topic} />
          <p className="mt-4 text-4xl font-semibold tracking-tight text-foreground tabular-nums">
            <ReadingValue topic={topic} reading={reading} />
          </p>
          <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
            {t(topicExplanationKeys[topic])}
          </p>
          <button
            type="button"
            className="mt-2 block text-left text-xs leading-snug font-medium text-primary underline decoration-primary/40 underline-offset-2 hover:decoration-current"
            onClick={(event) => inspect(topic, event.currentTarget)}
          >
            {t("whereMeasured")}
          </button>
          <p className="mt-2 text-sm font-medium">{primary.name}</p>
          <p className="mt-1 text-xs leading-snug text-muted-foreground">
            <StationLocation station={primary} includeProvider />
          </p>
          <ReadingAge reading={reading} />
          <Link
            to="/trends"
            search={{ place: placeId, topic, station: primary.id }}
            className="my-3 inline-flex min-h-10 items-center rounded-lg bg-primary px-4 py-2 font-medium text-primary-foreground"
          >
            {t("trendsView")}
          </Link>
          {topic === "air" && <AirDetails reading={reading} />}
          <MeasurementDetails
            initiallyOpen
            key={primary.id + topic}
            stationId={primary.id}
            topic={topic}
            observedAt={reading.observedAt}
          />
          {alternatives.length > 0 && (
            <details className="mt-2 text-xs text-foreground">
              <summary className="cursor-pointer font-medium">
                {t("otherMeasurements", { count: number(alternatives.length) })}
              </summary>
              <ul className="mt-1 max-h-52 divide-y divide-border overflow-y-auto">
                {alternatives.map((station) => {
                  const value = station.readings[topic]
                  if (!value) return null
                  return (
                    <li key={station.id}>
                      <button
                        type="button"
                        className="w-full py-2 text-left hover:text-primary"
                        onClick={() => select(station.id)}
                      >
                        <span className="block font-medium break-words">
                          {station.name}
                        </span>
                        <span className="block text-muted-foreground">
                          <StationLocation station={station} />
                        </span>
                        <span className="block font-semibold">
                          <ReadingValue topic={topic} reading={value} />
                        </span>
                        <ReadingAge reading={value} />
                      </button>
                    </li>
                  )
                })}
              </ul>
            </details>
          )}
        </>
      ) : (
        <div className="mt-3 space-y-1 text-xs leading-relaxed text-muted-foreground">
          <p className="font-medium">
            {t("noStoredNearby", { radius: number(radius) })}
          </p>
          {airMessage && <p role="status">{t(airMessage)}</p>}
        </div>
      )}
    </article>
  )
}

export function CityMeasurements({
  overview,
  select,
  inspect,
}: {
  overview: Discovery
  inspect: (topic: Topic, trigger: HTMLButtonElement) => void
  select: (id: string) => void
}) {
  const { t } = useI18n()
  const stations = new Map(
    overview.stations.map((station) => [station.id, station])
  )
  const activeTopic: Topic | null = useSearch({
    strict: false,
    select: (search) => search.topic ?? null,
  })
  const navigate = useNavigate()
  const setActiveTopic = (topic: Topic | null) => {
    void navigate({
      to: "/",
      replace: true,
      search: { place: overview.place.id, topic: topic ?? undefined },
    })
  }
  const previousTopic = useRef<Topic | null>(null)
  const rows = useRef<Partial<Record<Topic, HTMLButtonElement | null>>>({})
  const back = useRef<HTMLButtonElement>(null)
  useLayoutEffect(() => {
    if (activeTopic) back.current?.focus()
    else if (previousTopic.current) rows.current[previousTopic.current]?.focus()
    previousTopic.current = activeTopic
  }, [activeTopic])

  if (activeTopic) {
    const group = overview.topics[activeTopic]
    const nearby = group.stationIds.flatMap((id) => stations.get(id) ?? [])
    return (
      <section>
        <button
          ref={back}
          type="button"
          onClick={() => setActiveTopic(null)}
          className="mb-5 inline-flex min-h-9 items-center gap-1 rounded-md pr-2 text-sm font-medium text-primary hover:underline"
        >
          <ProductIcon icon={ArrowLeft01Icon} size={16} />
          {t("allReadings")}
        </button>
        <TopicDetail
          key={activeTopic}
          placeId={overview.place.id}
          topic={activeTopic}
          primary={group.primaryId ? stations.get(group.primaryId) : undefined}
          nearby={nearby}
          radius={group.radiusKm}
          airStatus={overview.meta}
          select={select}
          inspect={inspect}
        />
      </section>
    )
  }

  return (
    <section aria-label={t("allReadings")}>
      <p className="mb-4 text-sm leading-relaxed text-muted-foreground">
        {t("cityOverviewIntro")}
      </p>
      <Link
        to="/trends"
        search={{ place: overview.place.id }}
        className="mb-4 inline-flex min-h-9 items-center text-sm font-medium text-primary underline"
      >
        {t("trendsView")}
      </Link>
      <ul className="divide-y divide-border overflow-hidden rounded-xl border bg-card">
        {topics.map((topic) => {
          const id = overview.topics[topic].primaryId
          const station = id ? stations.get(id) : undefined
          const reading = station?.readings[topic]
          return (
            <li key={topic}>
              <button
                type="button"
                ref={(element) => {
                  rows.current[topic] = element
                }}
                className="group flex w-full items-center gap-3 px-3 py-4 text-left hover:bg-accent focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring sm:px-4"
                onClick={() => setActiveTopic(topic)}
              >
                <span
                  className={`grid size-9 shrink-0 place-items-center rounded-lg ${accent[topic]}`}
                >
                  <ProductIcon icon={icons[topic]} size={19} />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold">
                    {t(topicKeys[topic])}
                  </span>
                  {station && (
                    <ConditionAssessment
                      stationId={station.id}
                      topic={topic}
                      compact
                    />
                  )}
                  {station && (
                    <span className="block text-xs leading-relaxed text-muted-foreground">
                      {station.name}
                    </span>
                  )}
                </span>
                <span className="max-w-[42%] text-right">
                  <span className="block text-base font-semibold tabular-nums">
                    {reading ? (
                      <ReadingValue topic={topic} reading={reading} />
                    ) : (
                      t("unavailable")
                    )}
                  </span>
                  {reading && <ReadingAge reading={reading} compact />}
                </span>
                <ProductIcon
                  icon={ArrowRight01Icon}
                  size={14}
                  className="text-muted-foreground group-hover:text-primary"
                />
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

export function ReadingSource({
  topic,
  source,
  candidates,
  selectedId,
  select,
  close,
}: {
  topic: Topic
  source: NearbyStation
  candidates: NearbyStation[]
  selectedId?: string
  select: (id: string) => void
  close: () => void
}) {
  const { t, time } = useI18n()
  const heading = useRef<HTMLHeadingElement>(null)
  useLayoutEffect(() => {
    heading.current?.focus()
  }, [topic])
  const others = candidates
    .filter((station) => station.id !== source.id)
    .sort((a, b) => (a.distanceKm ?? Infinity) - (b.distanceKm ?? Infinity))
  const inspected = others.find((station) => station.id === selectedId)
  const inspectedRow = useRef<HTMLLIElement>(null)
  useLayoutEffect(() => {
    inspectedRow.current?.scrollIntoView({ block: "nearest" })
  }, [inspected?.id])
  const river = topic === "water" || topic === "discharge"
  function observation(station: NearbyStation) {
    const reading = station.readings[topic]
    if (!reading) return null
    return (
      <>
        <p className="mt-1 text-xl font-semibold">
          <ReadingValue topic={topic} reading={reading} />
        </p>
        <p className="text-sm">
          <StationLocation station={station} includeProvider />
        </p>
        {station.inArea !== true && (
          <p className="text-xs text-muted-foreground">
            {t(station.inArea === false ? "outsideArea" : "boundaryUnknown")}
          </p>
        )}
        <p className="mt-2 text-xs">
          <time dateTime={reading.observedAt}>{time(reading.observedAt)}</time>
          {reading.status !== "current" && <> · {t("conditionStale")}</>}
        </p>
      </>
    )
  }
  return (
    <section
      className="space-y-4"
      onKeyDown={(event) => {
        if (event.key === "Escape") close()
      }}
    >
      <button
        type="button"
        onClick={close}
        className="flex items-center gap-1 text-sm font-medium text-primary hover:underline"
      >
        <ProductIcon icon={ArrowLeft01Icon} size={16} />
        {t("backToReadings")}
      </button>
      <div>
        <p className="text-xs text-muted-foreground">{t(topicKeys[topic])}</p>
        <h3 ref={heading} tabIndex={-1} className="mt-1 text-lg font-semibold">
          {t("whereMeasured")}
        </h3>
      </div>
      <div className="rounded-xl border bg-card p-4">
        <h4 className="font-semibold">{source.name}</h4>
        {observation(source)}
      </div>
      <p className="text-xs text-muted-foreground">{t("sourceMapKey")}</p>
      {others.length > 0 && (
        <div>
          <h4 className="font-semibold">
            {t(river ? "sameRiverGauges" : "otherStations")}
          </h4>
          <ul className="mt-2 divide-y rounded-xl border bg-card px-3">
            {others.map((station) => (
              <li
                key={station.id}
                ref={inspected?.id === station.id ? inspectedRow : undefined}
              >
                <button
                  type="button"
                  aria-expanded={inspected?.id === station.id}
                  className="w-full py-2 text-left text-sm font-medium text-primary hover:underline"
                  onClick={() =>
                    select(
                      inspected?.id === station.id ? source.id : station.id
                    )
                  }
                >
                  {station.name}
                </button>
                {inspected?.id === station.id && (
                  <div className="pb-3">{observation(station)}</div>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}

export function SelectedStation({ station }: { station: NearbyStation }) {
  const { t, time } = useI18n()
  return (
    <>
      <p className="text-xs text-muted-foreground">
        <StationLocation station={station} includeProvider />
      </p>
      {station.source === "uba" && (
        <p className="mt-1 text-xs text-muted-foreground">
          {t(airTypeKeys[station.metadata?.stationType ?? ""] ?? "airStation")}
          {" · "}
          {t(
            airSettingKeys[station.metadata?.setting ?? ""] ??
              "airSettingUnknown"
          )}
        </p>
      )}
      <ul className="mt-3 divide-y divide-border">
        {topics
          .filter((topic) => station.products.includes(topic))
          .map((topic) => {
            const reading = station.readings[topic]
            return (
              <li key={topic} className="py-3">
                <h4 className="text-xs font-semibold">{t(topicKeys[topic])}</h4>
                <p className="mt-1 mb-2 text-xs leading-relaxed text-muted-foreground">
                  {t(topicExplanationKeys[topic])}
                </p>
                {reading ? (
                  <>
                    <p className="text-lg font-semibold">
                      <ReadingValue topic={topic} reading={reading} />
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {time(reading.observedAt)}
                    </p>
                    <ReadingAge reading={reading} />
                    <ConditionAssessment stationId={station.id} topic={topic} />
                    {topic === "air" && <AirDetails reading={reading} />}
                  </>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    {t("unavailable")}
                  </p>
                )}
                <MeasurementDetails
                  stationId={station.id}
                  topic={topic}
                  observedAt={reading?.observedAt}
                />
              </li>
            )
          })}
      </ul>
    </>
  )
}
