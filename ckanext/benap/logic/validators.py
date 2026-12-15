# coding=utf-8
from datetime import datetime
import re
import json
from itertools import count
from six import string_types
from ckan.common import _
from ckan.logic.validators import Invalid
from ckanext.scheming.validation import scheming_validator
import ckan.plugins.toolkit as toolkit
from ckan.lib.navl.dictization_functions import Missing, StopOnError
from ckanext.benap.helpers import (organisation_names_for_autocomplete, benap_get_organization_field_by_id,
                                   benap_get_organization_field_by_specified_field)
from ckanext.benap.util.forms import soft_compare_strings
# pattern from http://phoneregex.com/
phone_number_pattern = re.compile(
    r"\+(9[976]\d|8[987530]\d|6[987]\d|5[90]\d|42\d|3[875]\d|2[98654321]\d|9[8543210]|8[6421]|6[6543210]|5[87654321]|4[987654310]|3[9643210]|2[70]|7|1)\d{1,14}$"
)

https_pattern = re.compile(
    r"^https:\/\/"
)

http_pattern = re.compile(
    r"^http:\/\/"
)

def _old_value(key, context):
  package = context.get('package', None)
  field_name = key[-1] # key is a tuple, but need just field name
  if not package:
    return None
  if package.get(field_name, None) is not None:
    return package.get(field_name)
  elif hasattr(package, "extras"):
    return package.extras.get(field_name, None)
  else:
    return None

def phone_number_validator(value, context):
    if value:
        if not phone_number_pattern.match(value):
            raise Invalid(_('Phone number {number} is not a valid format').format(number=value))
    return value


def countries_covered_belgium(value, context):
    if value:
        if len(value) != 0 and u'http://publications.europa.eu/resource/authority/country/BEL' not in value:
            raise Invalid(_('Belgium is a required country'))
    return value


def is_after_start(key, flattened_data, errors, context):
    temporal_end_dict = None
    try:
        for k in flattened_data:
            if k == ('__extras',):
                temporal_end_dict = flattened_data[k]
            elif k == (u'temporal_end',):
                if temporal_end_dict and temporal_end_dict.get('temporal_end_date', None) and \
                        temporal_end_dict.get('temporal_end_time', None):
                    flattened_data[k] = temporal_end_dict['temporal_end_date'] + ' ' + temporal_end_dict[
                        'temporal_end_time']
                elif temporal_end_dict and temporal_end_dict.get('temporal_end_date', None):
                    flattened_data[k] = temporal_end_dict['temporal_end_date'] + ' 00:00:00.000000'
                else:
                    flattened_data[k] = ''
    except KeyError:
        return True
    if temporal_end_dict:
        start_date = temporal_end_dict.get('temporal_start_date', '') + ' ' + \
                     temporal_end_dict.get('temporal_start_time', '')
        end_date = temporal_end_dict.get('temporal_end_date', '') + ' ' + temporal_end_dict.get('temporal_end_time', '')
        if temporal_end_dict.get('temporal_end_date', None):
            if start_date > end_date:
                raise Invalid(_('Start date must be before end date'))
    return True


def remove_prefix(text, prefix):
    if text.startswith(prefix):
        return text[len(prefix):]
    return text


def https_validator(value, context):
    if value and value.startswith(('http', 'https')) and len(value) > 0:
        if not https_pattern.match(value):
            if http_pattern.match(value):
                value = remove_prefix(value, "http://")
            raise Invalid(_('URL {url} has to start with https://').format(url=value))
    return value


def modified_by_sysadmin(key, data, errors, context):
    """
    Validates if field is edited by sysadmin
    Denies request for any other user.
    If field is not changed, allows the request.
    """
    new_value = data.get(key)

    old_value = _old_value(key, context)

    is_changing = not soft_compare_strings(str(new_value), old_value)

    user = context.get("auth_user_obj")
    is_authorized = user.sysadmin
    if is_changing and not is_authorized:
        raise Invalid(_('Modification must be done by system administrator'))

def benap_keep_value_if_not_sysadmin(key, data, errors, context):
    """
    Keeps the old value if the user is not a sysadmin
    """
    user = context.get("auth_user_obj")
    is_authorized = user.sysadmin
    old_value = _old_value(key, context)
    if not is_authorized:
        data[key] = old_value


def is_choice_null(value):
    if isinstance(value, Missing) or value == '':
        return None
    return value


def contact_point_org_fields_consistency_check(key, flattened_data, errors, context):
    contact_point_name = flattened_data.get(('contact_point_name',))

    if contact_point_name in organisation_names_for_autocomplete():

        owner_org_id = flattened_data.get(('owner_org',))
        owner_org_title = benap_get_organization_field_by_id(owner_org_id, 'title')

        if owner_org_title == contact_point_name:
            owner_org = owner_org_id
        else:
            owner_org = benap_get_organization_field_by_specified_field(contact_point_name, 'id', 'title')

        if key == (u'contact_point_email',):
            contact_point_email = flattened_data.get(('contact_point_email',))
            publisher_email = benap_get_organization_field_by_id(owner_org, 'do_email')
            if contact_point_email != publisher_email:
                raise Invalid(
                    _('The contact point email must match the contact point organization\'s email: {}').format(
                        publisher_email))
        else:
            contact_point_tel = flattened_data.get(('contact_point_tel',))
            publisher_telephone_number = benap_get_organization_field_by_id(owner_org, 'do_tel')
            if contact_point_tel != publisher_telephone_number:
                raise Invalid(
                    _('The contact point telephone number must match the contact point organization\'s telephone number: {}').format(
                        publisher_telephone_number))


def fluent_tags_validator(key, flattened_data, errors, context):
    field_value = flattened_data.get(key)
    from ckantoolkit import h
    raw_choices = h.get_translated_tags()
    choices_list = [choice[0] for group in raw_choices for choice in group[0]]

    pattern = r"^[^,]+(,[^,]+)*$"
    if not field_value or not re.match(pattern, field_value):
        raise Invalid(_('Invalid format. Ensure the value is a comma-separated list of non-empty words.'))

    values = field_value.split(",")

    for value in values:
        if value not in choices_list:
            raise Invalid(_('Unexpected choice "%s".') % value)

def category_sub_category_validator(key, flattened_data, errors, context):
    # Retrieve the field value from the flattened data and parse it as a JSON object
    field_value = flattened_data.get(key)
    field_value = json.loads(field_value)

    # Extract the last element from the key to get the list item name
    list_item_name = key[-1]

    # Import the helper function to get the raw choices list
    from ckantoolkit import h
    raw_choices = h.benap_retrieve_raw_choices_list(list_item_name)

    # Build a choices dictionary where the key is the main category URL and the value is a list of associated
    # subcategory URLs
    choices_dict = {}
    for main_category, sub_categories in raw_choices:
        main_url = main_category[0][0]
        sub_urls = [sub_category[0] for sub_category in sub_categories]
        choices_dict[main_url] = sub_urls

    # Ensure that at least one main category is selected
    if not field_value:
        errors[key].append(_('Select at least one'))

    # Validate the main category and its subcategories in the field value
    for main_url, sub_urls in field_value.items():
        # Check if the main category exists in the result dictionary
        if main_url not in choices_dict:
            errors[key].append(_('unexpected choice "%s"') % main_url)
        else:
            # If there are subcategories, check if each one exists in the list of valid subcategories
            if sub_urls:
                for sub_url in sub_urls:
                    if sub_url not in choices_dict[main_url]:
                        errors[key].append(_('unexpected choice "%s"') % sub_url)

def license_fields_conditional_validation(key, flattened_data, errors, context):
    languages: list[str] = toolkit.config.get('ckan.locales_offered')

    _type, index, key_field_name = key
    def create_key(field_name):
        return ('resources', index, field_name)
    license_type = flattened_data.get(create_key('license_type'))
    conditions_usage_raw = flattened_data.get(create_key('conditions_usage'))
    try:
        conditions_usage = set(json.loads(conditions_usage_raw))
    except json.JSONDecodeError:
        conditions_usage = {conditions_usage_raw}
    field_value = flattened_data.get(key)

    if 'https://w3id.org/mobilitydcat-ap/conditions-for-access-and-usage/licence-provided' in conditions_usage:
        if key_field_name == 'license_type':
            if not field_value:
                raise Invalid(_('The license type is missing. This is required because "License" was chosen as the condition for usage.'))
        else:
            if license_type == 'Other':
                field_value = json.loads(field_value)
                if not any(field_value.get(lang) for lang in languages):
                    for lang in languages:
                        error_key = key[:-1] + (key[-1] + '-' + lang,)
                        errors.setdefault(error_key, []).append(_(
                            'The license text is missing. The license text is'
                            ' required for at least one language because "Other"'
                            ' was chosen as the license type.'
                        ))

    else:
        if field_value:
            if key_field_name == 'license_type':
                raise Invalid(_('No license type should be given. "Contract" is chosen as the condition for usage.'))
            else:
                field_value = json.loads(field_value)
                if any(field_value.values()):
                    raise Invalid(_('No license text should be given. "Contract" is chosen as the condition for usage.'))


def benap_tag_string_convert(key, flattened_data, errors, context):
    '''
    Takes a list of tags that is a comma-separated string (in data[key])
    and parses tag names. These are added to the data dict, enumerated. They
    are also validated on the length.
    '''
    if isinstance(flattened_data[key], string_types):
        tags = [tag.strip() \
                for tag in flattened_data[key].split(',') \
                if tag.strip()]
    else:
        tags = flattened_data[key]

    tags = [url.split("/")[-1].capitalize() for url in tags]

    current_index = max( [int(k[1]) for k in flattened_data.keys() if len(k) == 3 and k[0] == 'tags'] + [-1] )

    for num, tag in zip(count(current_index+1), tags):
        flattened_data[('tags', num, 'name')] = tag

    for tag in tags:
        MIN_TAG_LENGTH = 1
        if len(tag) < MIN_TAG_LENGTH:
            raise Invalid(
                _('Tag "%s" length is less than minimum %s') % (tag, MIN_TAG_LENGTH)
            )
        MAX_TAG_LENGTH = 1000
        if len(tag) > MAX_TAG_LENGTH:
            raise Invalid(
                _('Tag "%s" length is more than maximum %i') % (tag, MAX_TAG_LENGTH)
            )

        tagname_match = re.compile('[\w \-.]*$', re.UNICODE)
        if not tagname_match.match(tag):
            raise Invalid(_('Tag "%s" must be alphanumeric '
                            'characters or symbols: -_.') % (tag))

# handle nap_checked field. The input is a boolean (so convert date to True before calling this validator).
# This sets nap_checked field to the date the nap_checked was set to true in the form. This means:
# If value set from false (or "missing") to true, set value to 'today'. Anything else:
# - if set to true, but was already a date or true, keep the previous value
# - if set to false, set to false (which might remove the previous checked date)

# any new nap_checked values will be either False or a date.
# But the database still contains nap_checked equal to True for older data.

# Todo: If old data can be migrated away from (so no more "true" as value in database),
# the logic can be greatly simplified: only allow date or "empty" for nap_checked.
# This way, any logic for handling booleans can be removed.
def benap_convert_nap_checked(key, data, errors, context):
  old_value = _old_value(key, context)
  new_value = data.get(key)

  if new_value == False:
    data[key] = False
    return

  if new_value == True:
    # false to true => set to today
    if str(old_value) in ['False', 'false'] or old_value is None:
      data[key] = datetime.now().date().isoformat()
    else: # true or date to true  => keep previous value
      data[key] = old_value



# convert a date to "true". Leave anything else as is.
def benap_date_to_true(value):
  if isinstance(value, datetime):
      return True
  try:
      # check if string and ISO formatted date (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS)
      _date = datetime.fromisoformat(value)
      return True
  except (ValueError, TypeError):
      pass
  return value

def benap_to_boolean_if_bool(value):
    if isinstance(value, str) and value.lower() in ['true', 'false']:
        return value.lower() == 'true'

    return value

def benap_required_if_public(key, data, errors, context):
    value = data[key]
    public = data.get(("private",), 'True') == 'False'
    if not value and public:
        raise Invalid(_("This field is required"))


def benap_publisher_name_fields_check(key, flattened_data, errors, context):
    '''
    The publisher must be identified either by a full name (for an
    organization or entity), or by a person's first name and surname —
    not by both, nor by an incomplete person name.

    Runs on each of the three fields in form_to_db validation. When a
    field is not to be stored (the other option was provided), StopOnError
    is raised so the field is skipped and never converted into an extra.
    '''
    full_name = flattened_data.get(('publisher_full_name',))
    first_name = flattened_data.get(('publisher_firstname',))
    surname = flattened_data.get(('publisher_surname',))

    filled = lambda v: v is not None and not isinstance(v, Missing) and str(v).strip()

    has_full_name = bool(filled(full_name))
    has_first_name = bool(filled(first_name))
    has_surname = bool(filled(surname))
    person_complete = has_first_name and has_surname
    person_present = has_first_name or has_surname

    if key == ('publisher_full_name',):
        if has_full_name and person_present:
            raise Invalid(_('Publisher must be identified either by the full name, or by a first name and surname — not by both.'))
        if has_full_name:
            return
        if person_complete:
            flattened_data.pop(key, None)
            raise StopOnError
        if person_present:
            raise Invalid(_('Publisher person requires both the first name and the surname.'))
        raise Invalid(_('Provide either the publisher full name, or the first name and surname.'))
    if has_full_name and person_present:
        raise Invalid(_('Publisher must be identified either by the full name, or by a first name and surname — not by both.'))
    if has_full_name:
        flattened_data.pop(key, None)
        raise StopOnError
