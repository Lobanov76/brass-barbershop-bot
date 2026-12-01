"""Оценка визита: 1–5 звёзд. Плохая оценка → сразу администратору."""
from html import escape

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

import db
import keyboards as kbd
import knowledge as kb
import sheets
from common import admin_booking_text, notify_admins

router = Router()


class Feedback(StatesGroup):
    comment = State()


@router.callback_query(F.data.startswith("rate:"))
async def cb_rate(cb: CallbackQuery, state: FSMContext, bot: Bot):
    _, bid, stars = cb.data.split(":")
    b = db.get_booking(int(bid))
    if not b or b["user_id"] != cb.from_user.id:
        return await cb.answer()
    if b["rating"]:
        return await cb.answer("Вы уже оценили этот визит, спасибо!", show_alert=True)
    rating = int(stars)
    db.set_rating(b["id"], rating)
    await sheets.update_booking(b["id"], "Оценка", str(rating))
    await cb.answer("Спасибо за оценку!")
    try:
        if cb.message.animation:
            await cb.message.edit_caption(caption=f"Ваша оценка: {'⭐' * rating}")
        else:
            await cb.message.edit_text(f"Ваша оценка: {'⭐' * rating}")
    except Exception:
        pass

    if rating >= 4:
        await cb.message.answer(
            f"Спасибо! Очень рады, что понравилось 🙌\n\nЕсли не сложно, оставьте отзыв — это сильно помогает нам: {kb.SHOP['review_link']}",
            reply_markup=kbd.book_inline(),
            disable_web_page_preview=True,
        )
    else:
        await state.set_state(Feedback.comment)
        await state.update_data(feedback_bid=b["id"])
        await cb.message.answer("Нам очень жаль 😔 Расскажите, что пошло не так? Администратор лично разберётся.", reply_markup=kbd.cancel_kb())
        await notify_admins(bot, admin_booking_text(b, f"⚠️ <b>Низкая оценка: {'⭐' * rating}</b>"))


@router.message(Feedback.comment, F.text == kbd.BTN_CANCEL)
async def feedback_skip(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Хорошо. Спасибо, что оценили визит!", reply_markup=kbd.main_menu())


@router.message(Feedback.comment, F.text)
async def feedback_comment(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    await state.clear()
    await message.answer("Спасибо, передал администратору. Он свяжется с вами в ближайшее время.", reply_markup=kbd.main_menu())
    await notify_admins(bot, f"📝 <b>Комментарий к визиту №{data.get('feedback_bid')}</b>\n\n«{escape(message.text)}»")
