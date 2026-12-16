/**
 * All monetary amounts in RupeeTrace are stored strictly as integer Paise
 * (1 INR = 100 Paise) to guarantee zero floating-point rounding drift.
 */
export type Paise = number;

export type PaymentMethod = 'prepaid' | 'cod';

export type SourceSystem =
  | 'shopify'
  | 'razorpay'
  | 'cashfree'
  | 'shiprocket'
  | 'delhivery'
  | 'hdfc_bank';

export type RecordType =
  | 'order'
  | 'payment'
  | 'settlement'
  | 'remittance'
  | 'refund'
  | 'fee'
  | 'bank_credit'
  | 'bank_debit'
  | 'adjustment';

export type MatchStatus =
  | 'fully_matched'
  | 'partly_matched'
  | 'unmatched'
  | 'waiting_missing_data'
  | 'not_yet_due'
  | 'delayed'
  | 'under_review'
  | 'legitimate_variance'
  | 'confirmed_discrepancy'
  | 'resolved';

export type ReasonCode =
  | 'MISSING_BANK_CREDIT'
  | 'PARTIAL_SETTLEMENT'
  | 'PARTIAL_REMITTANCE'
  | 'INCORRECT_FEE'
  | 'UNEXPECTED_DEDUCTION'
  | 'DUPLICATE_TRANSACTION'
  | 'REFUND_MISMATCH'
  | 'MISSING_REFUND'
  | 'MISSING_ORDER_REF'
  | 'MISSING_SETTLEMENT_REF'
  | 'UNMATCHED_BANK_CREDIT'
  | 'DELAYED_SETTLEMENT'
  | 'DELAYED_REMITTANCE'
  | 'WEIGHT_DISCREPANCY'
  | 'RTO_CHARGE_DISCREPANCY'
  | 'DATA_MISSING'
  | 'PDF_PARSING_UNCERTAINTY'
  | 'UNKNOWN';

export type RecoveryStatus =
  | 'found'
  | 'ready_for_review'
  | 'approved'
  | 'submitted'
  | 'awaiting_response'
  | 'recovered'
  | 'rejected'
  | 'written_off'
  | 'legitimate_variance';

export type MatchingRuleUsed =
  | 'EXACT_UTR_AND_BATCH_ID'
  | 'EXACT_ORDER_ID_PAYMENT_ID'
  | 'EXACT_AWB_AND_REMITTANCE_ID'
  | 'PROVIDER_ALIAS_NORMALIZED'
  | 'COMPOSITE_AMOUNT_DATE_WINDOW'
  | 'MANUAL_HUMAN_OVERRIDE'
  | 'UNMATCHED';

export interface SourceProvenance {
  sourceFileId: string;
  sourceFileName: string;
  rowOrPage: string;
  ingestionMethod: 'api' | 'csv' | 'excel' | 'pdf_ocr';
  extractionConfidence: number; // 0 to 100
  needsOcrReview?: boolean;
  rawSnapshot: Record<string, string | number>;
}

export interface RateCardConfig {
  id: string;
  provider: SourceSystem;
  label: string;
  feePercentBps: number; // basis points: 200 = 2.00%
  gstOnFeePercent: number; // e.g., 18
  fixedFeePaise: Paise; // e.g., COD handling or flat fee
  rtoChargePaise: Paise;
  expectedSettlementDays: number; // T+N business/calendar days
}

export interface StoreOrder {
  orderId: string;
  orderNumber: string;
  orderDate: string; // YYYY-MM-DD
  customerCity: string;
  skuSummary: string;
  paymentMethod: PaymentMethod;
  grossAmountPaise: Paise;
  discountPaise: Paise;
  netOrderAmountPaise: Paise;
  fulfillmentStatus: 'delivered' | 'in_transit' | 'rto_delivered' | 'cancelled' | 'returned';
  gateway?: 'razorpay' | 'cashfree';
  paymentId?: string;
  courier?: 'shiprocket' | 'delhivery';
  awbNumber?: string;
  codCollectedPaise?: Paise;
  declaredWeightGrams?: number;
  chargedWeightGrams?: number;
  provenance: SourceProvenance;
}

export interface ProviderBatch {
  batchId: string;
  flowType: PaymentMethod;
  provider: 'razorpay' | 'cashfree' | 'shiprocket' | 'delhivery';
  batchDate: string;
  expectedPayoutDate: string;
  utr?: string;
  sourceReportedGrossPaise: Paise;
  sourceReportedFeesPaise: Paise; // includes gateway/courier fees
  sourceReportedGstPaise: Paise;
  sourceReportedRefundsOrRtoPaise: Paise;
  sourceReportedExtraDeductionPaise: Paise;
  sourceReportedNetPaise: Paise;
  orderIds: string[];
  deductionNote?: string;
  provenance: SourceProvenance;
}

export interface BankTransaction {
  bankTxId: string;
  bankName: string;
  accountMasked: string;
  transactionDate: string;
  valueDate: string;
  direction: 'credit' | 'debit';
  amountPaise: Paise;
  utr: string;
  description: string;
  detectedProvider?: SourceSystem;
  matchedBatchId?: string;
  classification?: 'settlement_credit' | 'remittance_credit' | 'unidentified' | 'internal_transfer' | 'working_capital';
  matchingRule?: MatchingRuleUsed;
  matchConfidence?: number;
  provenance: SourceProvenance;
}

export interface RefundRecord {
  refundId: string;
  orderId: string;
  paymentMethod: PaymentMethod;
  provider: SourceSystem;
  initiatedDate: string;
  completedDate?: string;
  amountPaise: Paise;
  expectedRefundPaise: Paise;
  returnReceived: boolean;
  gatewayFeeReversedPaise: Paise;
  issueFlag?:
    | 'duplicate_refund'
    | 'refund_without_return'
    | 'return_without_refund'
    | 'stuck_pending'
    | 'amount_mismatch'
    | 'fee_not_reversed';
  status: 'completed' | 'pending' | 'failed';
  note: string;
  provenance: SourceProvenance;
}

export interface DataGapWarning {
  id: string;
  severity: 'critical' | 'warning' | 'info';
  sourceSystem: SourceSystem;
  title: string;
  missingRangeOrField: string;
  affectedCount: number;
  impactDescription: string;
  recommendedAction: string;
}

export interface OrderTimelineEvent {
  timestamp: string;
  stage: string;
  sourceSystem: SourceSystem;
  referenceId: string;
  amountPaise?: Paise;
  direction?: 'inflow' | 'deduction' | 'neutral';
  status: 'verified' | 'warning' | 'discrepancy' | 'pending';
  detail: string;
  provenance: SourceProvenance;
}

export interface ReconciledBatchResult {
  batch: ProviderBatch;
  linkedOrders: StoreOrder[];
  missingOrderIds: string[];
  bankCredit?: BankTransaction;
  // Deterministic 3-Way Verification Amounts
  expectedGrossPaise: Paise;
  expectedFeesAndGstPaise: Paise;
  expectedRefundsOrRtoPaise: Paise;
  expectedNetPayoutPaise: Paise;
  sourceReportedNetPaise: Paise;
  bankCreditedPaise: Paise;
  // Differences
  expectedVsSourceDiffPaise: Paise; // positive = source reported less than expected
  sourceVsBankDiffPaise: Paise; // positive = bank received less than source reported
  expectedVsBankDiffPaise: Paise; // total gap between expected & bank
  status: MatchStatus;
  reasonCode?: ReasonCode;
  matchingRule: MatchingRuleUsed;
  explanation: string;
  isWithinSettlementWindow: boolean;
  hasMissingDataDependency: boolean;
}

export interface RecoveryCase {
  caseId: string;
  provider: SourceSystem;
  flowType: PaymentMethod;
  batchId?: string;
  orderIds: string[];
  amountPaise: Paise;
  reasonCode: ReasonCode;
  title: string;
  explanation: string;
  detectionDate: string;
  deadlineDate: string;
  status: RecoveryStatus;
  owner: string;
  recoveryEligibility: 'recoverable' | 'needs_info' | 'not_yet_due' | 'legitimate_variance';
  evidenceSummary: {
    expectedPaise: Paise;
    reportedPaise: Paise;
    bankCreditedPaise: Paise;
    utrOrAwb: string;
    sourceRefs: string[];
  };
  disputeDraft: string;
  humanVerifiedForSubmit: boolean;
  activityLog: { timestamp: string; actor: string; action: string }[];
}

export interface AuditLogEntry {
  id: string;
  timestamp: string;
  actor: string;
  role: 'Founder' | 'Finance Head' | 'Ops Lead' | 'Admin' | 'System Engine';
  actionType:
    | 'RECONCILIATION_RUN'
    | 'MANUAL_BANK_MATCH'
    | 'PDF_ROW_VERIFIED'
    | 'DISPUTE_APPROVED'
    | 'DISPUTE_SUBMITTED'
    | 'RECOVERY_MARKED'
    | 'RATE_CARD_UPDATED'
    | 'CSV_INGESTED';
  summary: string;
  referenceId: string;
}

export interface BrandScenario {
  id: string;
  brandName: string;
  tagline: string;
  category: string;
  monthlyOrdersApprox: number;
  codSharePercent: number;
  asOfDate: string; // Reference "today" for settlement window calculation
  rateCards: RateCardConfig[];
  orders: StoreOrder[];
  batches: ProviderBatch[];
  bankTransactions: BankTransaction[];
  refunds: RefundRecord[];
  dataGaps: DataGapWarning[];
  initialRecoveryOverrides?: Record<
    string,
    { status: RecoveryStatus; recoveredAt?: string; note?: string }
  >;
}

export interface ReconciliationSummary {
  asOfDate: string;
  totalGrossOrderPaise: Paise;
  totalLegitimateDeductionsPaise: Paise; // verified fees + GST + valid refunds/RTO
  totalExpectedNetPaise: Paise;
  totalSourceReportedPaise: Paise;
  totalBankCreditedVerifiedPaise: Paise;
  totalPendingInWindowPaise: Paise;
  totalDelayedPaise: Paise;
  totalConfirmedDiscrepancyPaise: Paise;
  totalWaitingMissingDataPaise: Paise;
  totalUnmatchedBankCreditsPaise: Paise;
  prepaidSummary: {
    ordersCount: number;
    expectedNetPaise: Paise;
    bankCreditedPaise: Paise;
    pendingPaise: Paise;
    discrepancyPaise: Paise;
  };
  codSummary: {
    ordersCount: number;
    expectedNetPaise: Paise;
    bankCreditedPaise: Paise;
    pendingPaise: Paise;
    discrepancyPaise: Paise;
  };
  matchedOrdersCount: number;
  totalOrdersCount: number;
  reconciliationRatePercent: number;
}
